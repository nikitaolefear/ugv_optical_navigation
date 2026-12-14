"""Decode VESC UAVCAN RTData and map both drives without a second serial owner.

Libcanard scalar decode is the Pixhawk/VESC bit order for unaligned tail fields.
PWM is not duty. Missing values stay unavailable.
"""
from __future__ import annotations

import math
import os
import struct
import time

DT_RTDATA = 20601
DT_ESC_STATUS = 1034
CAN_FORWARD_CMD = 32000
CAN_FORWARD_MARKER = "/run/ugv-day43-vesc-rtdata/can-forward-admitted"
UNAVAILABLE = "НЕДОСТУПНО"

# Physical map after operator Index write and live Pixhawk slots.
DRIVE_MAP = {
    2: dict(side="left", operator_index=1, pixhawk_slot=1, servo=2, function="ThrottleLeft"),
    1: dict(side="right", operator_index=2, pixhawk_slot=2, servo=3, function="ThrottleRight"),
}

RTDATA_FLOATS = (
    "volt_in", "volt_d", "volt_q",
    "temp_mos_max", "temp_mos_1", "temp_mos_2", "temp_mos_3",
    "temp_motor_max", "temp_motor_1", "temp_motor_2",
    "curr_motor", "curr_in", "curr_d", "curr_q",
    "roll", "pitch", "yaw", "acc_x", "acc_y", "acc_z", "gyro_x", "gyro_y", "gyro_z",
    "erpm", "rpm", "duty",
    "ah_used", "ah_charged", "wh_used", "wh_charged",
    "encoder_pos", "battery_level", "battery_wh_tot",
)


def f16(raw: int) -> float:
    return struct.unpack("<e", struct.pack("<H", raw & 0xFFFF))[0]


def copy_bit_array(src: bytes, src_offset: int, src_len: int) -> bytes:
    dst = bytearray((src_len + 7) // 8)
    src_i = src_offset
    dst_i = 0
    last_bit = src_offset + src_len
    while last_bit - src_i:
        src_bit_offset = src_i % 8
        dst_bit_offset = dst_i % 8
        max_offset = max(src_bit_offset, dst_bit_offset)
        copy_bits = min(last_bit - src_i, 8 - max_offset)
        write_mask = ((0xFF00 >> copy_bits) & 0xFF) >> dst_bit_offset
        src_data = ((src[src_i // 8] << src_bit_offset) & 0xFF) >> dst_bit_offset
        dst[dst_i // 8] = (dst[dst_i // 8] & (~write_mask & 0xFF)) | (src_data & write_mask)
        src_i += copy_bits
        dst_i += copy_bits
    return bytes(dst)


def libcanard_read(data: bytes, bit_offset: int, bit_length: int, signed: bool = False):
    if bit_offset + bit_length > len(data) * 8:
        return None
    storage = bytearray(copy_bit_array(data, bit_offset, bit_length))
    if bit_length % 8:
        storage[bit_length // 8] >>= (8 - (bit_length % 8)) & 7
    if bit_length <= 8:
        value = storage[0]
    elif bit_length <= 16:
        value = int.from_bytes(storage[:2], "little")
    elif bit_length <= 32:
        value = int.from_bytes(storage[:4], "little")
    else:
        value = int.from_bytes(storage[:8], "little")
    if signed and (value & (1 << (bit_length - 1))):
        value -= 1 << bit_length
    return value


def decode_esc_status(blob: bytes):
    if len(blob) < 14:
        return None
    error_count = libcanard_read(blob, 0, 32)
    voltage = f16(libcanard_read(blob, 32, 16))
    current = f16(libcanard_read(blob, 48, 16))
    temperature = f16(libcanard_read(blob, 64, 16))
    rpm = libcanard_read(blob, 80, 18, True)
    power = libcanard_read(blob, 98, 7)
    esc_index = libcanard_read(blob, 105, 5)
    if None in (error_count, rpm, power, esc_index):
        return None
    return dict(
        error_count=error_count,
        voltage=voltage,
        current=current,
        temperature_c=None if temperature != temperature else temperature - 273.15,
        rpm=rpm,
        power_rating_pct=power,
        esc_index=esc_index,
    )


def decode_rtdata(blob: bytes):
    if len(blob) < 68:
        return None
    out = {}
    for index, name in enumerate(RTDATA_FLOATS):
        raw = int.from_bytes(blob[index * 2:index * 2 + 2], "little")
        value = f16(raw)
        out[name] = value if math.isfinite(value) else None
    out["fault_code"] = blob[66]
    out["vesc_id"] = blob[67]
    return out


def decode_uavcan_id(can_id: int):
    raw = can_id & 0x1FFFFFFF
    src = raw & 0x7F
    service = (raw >> 7) & 0x1
    if service:
        dest = (raw >> 8) & 0x7F
        dtype = (raw >> 16) & 0xFF
        request = (raw >> 15) & 0x1
    else:
        dest = None
        dtype = (raw >> 8) & 0xFFFF
        request = None
    return src, service, dtype, dest, request


class CanAssembler:
    def __init__(self):
        self.transfers = {}

    def push(self, can_id: int, data: bytes):
        src, service, dtype, dest, request = decode_uavcan_id(can_id)
        if not data:
            return None
        tail = data[-1]
        payload = data[:-1]
        start = bool(tail & 0x80)
        end = bool(tail & 0x40)
        toggle = bool(tail & 0x20)
        tid = tail & 0x1F
        key = (src, service, dtype, dest, tid)
        if start:
            self.transfers[key] = {"parts": [payload], "toggle": toggle, "multi": not end}
        elif key in self.transfers:
            expected = not self.transfers[key]["toggle"]
            if toggle != expected:
                self.transfers.pop(key, None)
                return None
            self.transfers[key]["parts"].append(payload)
            self.transfers[key]["toggle"] = toggle
        else:
            return None
        if not end or key not in self.transfers:
            return None
        rec = self.transfers.pop(key)
        blob = b"".join(rec["parts"])
        if rec["multi"]:
            if len(blob) < 2:
                return None
            blob = blob[2:]
        return dict(src=src, service=service, dtype=dtype, dest=dest, request=request, blob=blob)


def drive_record(vesc_id, sample, age_s, fresh):
    mapping = DRIVE_MAP.get(vesc_id)
    if mapping is None or sample is None:
        return dict(state=UNAVAILABLE, vesc_id=vesc_id)
    def field(name):
        value = sample.get(name)
        if value is None or (isinstance(value, float) and not math.isfinite(value)):
            return UNAVAILABLE
        return value
    return dict(
        state="FRESH" if fresh else "STALE",
        side=mapping["side"],
        vesc_id=vesc_id,
        operator_index=mapping["operator_index"],
        pixhawk_slot=mapping["pixhawk_slot"],
        servo=mapping["servo"],
        function=mapping["function"],
        duty=field("duty"),
        rpm=field("rpm"),
        voltage_v=field("volt_in"),
        motor_current_a=field("curr_motor"),
        battery_current_a=field("curr_in"),
        fault_code=field("fault_code"),
        age_s=age_s,
        pwm_is_duty=False,
    )


class RtDataStore:
    def __init__(self, timeout_s=3.0, clock=time.monotonic):
        self.timeout_s = timeout_s
        self.clock = clock
        self.assembler = CanAssembler()
        self.samples = {}
        self.esc_status = {}
        self.frame_count = 0
        self.rtdata_count = 0

    def ingest_frame(self, can_id, data, length=None):
        payload = bytes(data[: length if length is not None else len(data)])
        self.frame_count += 1
        rec = self.assembler.push(int(can_id), payload)
        if rec is None or rec["service"] != 0:
            return
        now = self.clock()
        if rec["dtype"] == DT_RTDATA:
            decoded = decode_rtdata(rec["blob"])
            if decoded is None:
                return
            vesc_id = decoded.get("vesc_id")
            if vesc_id not in DRIVE_MAP or rec["src"] != vesc_id:
                return
            decoded["src"] = rec["src"]
            self.samples[vesc_id] = (now, decoded)
            self.rtdata_count += 1
        elif rec["dtype"] == DT_ESC_STATUS:
            decoded = decode_esc_status(rec["blob"])
            if decoded is not None:
                decoded["src"] = rec["src"]
                self.esc_status[rec["src"]] = (now, decoded)

    def snapshot(self, active=True):
        now = self.clock()
        drives = {}
        for vesc_id, mapping in DRIVE_MAP.items():
            item = self.samples.get(vesc_id)
            if item is None:
                drives[mapping["side"]] = dict(
                    state=UNAVAILABLE, side=mapping["side"], vesc_id=vesc_id,
                    operator_index=mapping["operator_index"], pixhawk_slot=mapping["pixhawk_slot"],
                    servo=mapping["servo"], function=mapping["function"],
                    duty=UNAVAILABLE, rpm=UNAVAILABLE, voltage_v=UNAVAILABLE,
                    motor_current_a=UNAVAILABLE, battery_current_a=UNAVAILABLE,
                    fault_code=UNAVAILABLE, age_s=None, pwm_is_duty=False,
                )
                continue
            stamp, sample = item
            age = max(0.0, now - stamp)
            drives[mapping["side"]] = drive_record(vesc_id, sample, round(age, 3), active and age <= self.timeout_s)
            drives[mapping["side"]]["received_monotonic_s"] = stamp
        return dict(
            source="vesc.RTData",
            dtype=DT_RTDATA,
            sole_serial_owner=True,
            second_serial_owner=False,
            can_forward_required=True,
            frame_count=self.frame_count,
            rtdata_count=self.rtdata_count,
            left=drives["left"],
            right=drives["right"],
            esc_index_decode="libcanard",
            mapping="vesc_id_and_live_pixhawk_slots",
        )


class CanForwardGate:
    """Request CAN_FORWARD only on the existing Owner FD after a boot marker."""

    def __init__(self, encoder, marker=CAN_FORWARD_MARKER, clock=time.monotonic):
        self.encoder = encoder
        self.marker = marker
        self.clock = clock
        self.enabled = False
        self.last_request = None
        self.last_bus = None

    def admitted(self) -> bool:
        return os.path.isfile(self.marker)

    def _send(self, fd, bus: int) -> None:
        msg = self.encoder.command_long_encode(1, 1, CAN_FORWARD_CMD, 0, float(bus), 0, 0, 0, 0, 0, 0)
        os.write(fd, msg.pack(self.encoder))
        self.last_bus = bus

    def tick(self, fd, *, hold, disarmed, stop_latch, inhibit) -> None:
        safe = bool(hold and disarmed and stop_latch and inhibit and self.admitted())
        if not safe:
            if self.enabled:
                self._send(fd, 0)
                self.enabled = False
            return
        now = self.clock()
        if self.last_request is None or now - self.last_request >= 2.0:
            self._send(fd, 1)
            self.last_request = now
            self.enabled = True

    def close(self, fd) -> None:
        if self.enabled:
            self._send(fd, 0)
            self.enabled = False
