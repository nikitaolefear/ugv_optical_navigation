"""Offline tests for RTData decode, libcanard esc_index, and Owner mapping."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from vesc_rtdata import (  # noqa: E402
    CAN_FORWARD_CMD,
    DRIVE_MAP,
    CanForwardGate,
    RtDataStore,
    decode_esc_status,
    decode_rtdata,
    libcanard_read,
)

# Captured after ID change. Voltage matched live Pixhawk slots.
ESC_NODE1 = bytes.fromhex("00000000095400008b5c00000008")
ESC_NODE2 = bytes.fromhex("00000000055400008c5c00000004")
def rtdata_blob(vesc_id, duty, rpm, volt, curr_motor, curr_in, fault):
    names = [
        volt, 0, 0,
        17.5, 0, 0, 0,
        -86.25, 0, 0,
        curr_motor, curr_in, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0,
        rpm, rpm, duty,
        0, 0, 0, 0,
        0, 0, 0,
    ]
    blob = bytearray()
    for value in names:
        blob.extend(struct_f16(value))
    blob.append(fault)
    blob.append(vesc_id)
    return bytes(blob)


def struct_f16(value):
    import struct
    return struct.pack("<e", float(value))


def uavcan_id(src, dtype):
    return 0x80000000 | ((dtype & 0xFFFF) << 8) | (src & 0x7F)


def frames_for(src, dtype, blob, tid=1):
    can_id = uavcan_id(src, dtype)
    if len(blob) <= 7:
        return [(can_id, blob + bytes([0xC0 | (tid & 0x1F)]))]
    crc = b"\x00\x00"
    payload = crc + blob
    frames = []
    offset = 0
    toggle = False
    first = True
    while offset < len(payload):
        chunk = payload[offset:offset + 7]
        offset += len(chunk)
        end = offset >= len(payload)
        tail = (0x80 if first else 0) | (0x40 if end else 0) | (0x20 if toggle else 0) | (tid & 0x1F)
        frames.append((can_id, chunk + bytes([tail])))
        first = False
        toggle = not toggle
    return frames


class DecodeTests(unittest.TestCase):
    def test_libcanard_esc_index_matches_live_slots(self):
        left = decode_esc_status(ESC_NODE2)
        right = decode_esc_status(ESC_NODE1)
        self.assertEqual(left["esc_index"], 1)
        self.assertEqual(right["esc_index"], 2)
        self.assertAlmostEqual(left["voltage"], 64.3125, places=4)
        self.assertAlmostEqual(right["voltage"], 64.5625, places=4)

    def test_lsb_tail_is_not_used_for_mapping(self):
        # Unaligned uint5 must follow libcanard, not LSB-first observer parse.
        self.assertEqual(libcanard_read(ESC_NODE1, 105, 5), 2)
        self.assertEqual(libcanard_read(ESC_NODE2, 105, 5), 1)

    def test_rtdata_fields(self):
        blob = rtdata_blob(2, 0.00056, 0.0, 64.3125, 0.0, 0.0, 0)
        decoded = decode_rtdata(blob)
        self.assertEqual(decoded["vesc_id"], 2)
        self.assertAlmostEqual(decoded["duty"], 0.00056, places=3)
        self.assertEqual(decoded["fault_code"], 0)
        self.assertAlmostEqual(decoded["volt_in"], 64.3125, places=3)


class StoreTests(unittest.TestCase):
    def test_maps_both_drives_from_rtdata(self):
        store = RtDataStore(clock=lambda: 10.0)
        for src, vesc_id, duty, volt in ((2, 2, 0.00056, 64.3125), (1, 1, -0.00021, 64.5625)):
            blob = rtdata_blob(vesc_id, duty, 0.0, volt, 0.0, 0.0, 0)
            for can_id, data in frames_for(src, 20601, blob, tid=src):
                store.ingest_frame(can_id, data, len(data))
        snap = store.snapshot(active=True)
        self.assertEqual(snap["left"]["vesc_id"], 2)
        self.assertEqual(snap["left"]["pixhawk_slot"], 1)
        self.assertEqual(snap["left"]["servo"], 2)
        self.assertEqual(snap["right"]["vesc_id"], 1)
        self.assertEqual(snap["right"]["pixhawk_slot"], 2)
        self.assertEqual(snap["right"]["servo"], 3)
        self.assertNotEqual(snap["left"]["duty"], "НЕДОСТУПНО")
        self.assertFalse(snap["left"]["pwm_is_duty"])
        self.assertTrue(snap["sole_serial_owner"])
        self.assertFalse(snap["second_serial_owner"])

    def test_missing_rtdata_is_unavailable(self):
        snap = RtDataStore().snapshot()
        self.assertEqual(snap["left"]["duty"], "НЕДОСТУПНО")
        self.assertEqual(snap["right"]["fault_code"], "НЕДОСТУПНО")


class GateTests(unittest.TestCase):
    def test_no_marker_does_not_send(self):
        writes = []

        class Enc:
            def command_long_encode(self, *args):
                writes.append(args)
                return self

            def pack(self, _encoder):
                return b"x"

        gate = CanForwardGate(Enc(), marker="/tmp/ugv-day43-missing-marker")
        gate.tick(1, hold=True, disarmed=True, stop_latch=True, inhibit=True)
        self.assertEqual(writes, [])
        self.assertFalse(gate.enabled)

    def test_marker_sends_only_when_protected(self):
        writes = []

        class Enc:
            def command_long_encode(self, *args):
                writes.append(args)
                return self

            def pack(self, _encoder):
                return b"x"

        fd, path = tempfile.mkstemp()
        os.close(fd)
        try:
            gate = CanForwardGate(Enc(), marker=path, clock=lambda: 1.0)
            original = os.write
            os.write = lambda _fd, data: len(data)
            try:
                gate.tick(1, hold=True, disarmed=True, stop_latch=True, inhibit=True)
                gate.tick(1, hold=False, disarmed=True, stop_latch=True, inhibit=True)
            finally:
                os.write = original
        finally:
            os.remove(path)
        self.assertEqual(writes[0][2], CAN_FORWARD_CMD)
        self.assertEqual(writes[0][4], 1.0)
        self.assertEqual(writes[-1][4], 0.0)
        self.assertFalse(gate.enabled)


if __name__ == "__main__":
    unittest.main()
