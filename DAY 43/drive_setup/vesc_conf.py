"""Read-only VESC mcconf/appconf over native CAN, using the existing Owner FD.

Only COMM_GET_MCCONF and COMM_GET_APPCONF are sent. Motor commands and
config writes are refused. Missing values stay НЕДОСТУПНО.
"""
from __future__ import annotations

import json
import os
import time

from vesc_conf_fields import (
    APPCONF_SIGNATURE,
    MCCONF_SIGNATURE,
    parse_appconf,
    parse_mcconf,
)

UNAVAILABLE = "НЕДОСТУПНО"
COMM_GET_MCCONF = 14
COMM_GET_APPCONF = 17
ALLOWED_COMM = frozenset((COMM_GET_MCCONF, COMM_GET_APPCONF))
FORBIDDEN_COMM = frozenset((13, 16, 5, 6, 7, 8, 9))  # SET_* and motor SET packets in COMM space unused; CAN motor packets blocked separately
CAN_PACKET_FILL_RX_BUFFER = 5
CAN_PACKET_FILL_RX_BUFFER_LONG = 6
CAN_PACKET_PROCESS_RX_BUFFER = 7
CAN_PACKET_PROCESS_SHORT_BUFFER = 8
FORBIDDEN_CAN_PACKETS = frozenset((0, 1, 2, 3, 4, 12))  # SET_DUTY/CURRENT/CURRENT_BRAKE/RPM/POS/HANDBRAKE
FLAG_EFF = 1 << 31
CAN1_BUS = 0  # MAVLink CAN_FRAME.bus is HAL index; CAN_FORWARD param1=1 maps to bus 0
SENDER_ID = 254
RESULT_PATH = "/home/ugvs2/.local/state/ugv-hmi/vesc-conf-read.json"
MARKER = "/run/ugv-day43-vesc-conf/read-admitted"
REQUESTS = (
    ("left", 2, COMM_GET_MCCONF),
    ("left", 2, COMM_GET_APPCONF),
    ("right", 1, COMM_GET_MCCONF),
    ("right", 1, COMM_GET_APPCONF),
)
CAN_MODE_NAMES = {
    0: "CAN_MODE_VESC",
    1: "CAN_MODE_UAVCAN",
    2: "CAN_MODE_COMM_BRIDGE",
    3: "CAN_MODE_UNUSED",
    4: "CAN_MODE_VESC_UAVCAN",
}

CRC16_TAB = (
    0x0000, 0x1021, 0x2042, 0x3063, 0x4084, 0x50A5, 0x60C6, 0x70E7, 0x8108, 0x9129,
    0xA14A, 0xB16B, 0xC18C, 0xD1AD, 0xE1CE, 0xF1EF, 0x1231, 0x0210, 0x3273, 0x2252,
    0x52B5, 0x4294, 0x72F7, 0x62D6, 0x9339, 0x8318, 0xB37B, 0xA35A, 0xD3BD, 0xC39C,
    0xF3FF, 0xE3DE, 0x2462, 0x3443, 0x0420, 0x1401, 0x64E6, 0x74C7, 0x44A4, 0x5485,
    0xA56A, 0xB54B, 0x8528, 0x9509, 0xE5EE, 0xF5CF, 0xC5AC, 0xD58D, 0x3653, 0x2672,
    0x1611, 0x0630, 0x76D7, 0x66F6, 0x5695, 0x46B4, 0xB75B, 0xA77A, 0x9719, 0x8738,
    0xF7DF, 0xE7FE, 0xD79D, 0xC7BC, 0x48C4, 0x58E5, 0x6886, 0x78A7, 0x0840, 0x1861,
    0x2802, 0x3823, 0xC9CC, 0xD9ED, 0xE98E, 0xF9AF, 0x8948, 0x9969, 0xA90A, 0xB92B,
    0x5AF5, 0x4AD4, 0x7AB7, 0x6A96, 0x1A71, 0x0A50, 0x3A33, 0x2A12, 0xDBFD, 0xCBDC,
    0xFBBF, 0xEB9E, 0x9B79, 0x8B58, 0xBB3B, 0xAB1A, 0x6CA6, 0x7C87, 0x4CE4, 0x5CC5,
    0x2C22, 0x3C03, 0x0C60, 0x1C41, 0xEDAE, 0xFD8F, 0xCDEC, 0xDDCD, 0xAD2A, 0xBD0B,
    0x8D68, 0x9D49, 0x7E97, 0x6EB6, 0x5ED5, 0x4EF4, 0x3E13, 0x2E32, 0x1E51, 0x0E70,
    0xFF9F, 0xEFBE, 0xDFDD, 0xCFFC, 0xBF1B, 0xAF3A, 0x9F59, 0x8F78, 0x9188, 0x81A9,
    0xB1CA, 0xA1EB, 0xD10C, 0xC12D, 0xF14E, 0xE16F, 0x1080, 0x00A1, 0x30C2, 0x20E3,
    0x5004, 0x4025, 0x7046, 0x6067, 0x83B9, 0x9398, 0xA3FB, 0xB3DA, 0xC33D, 0xD31C,
    0xE37F, 0xF35E, 0x02B1, 0x1290, 0x22F3, 0x32D2, 0x4235, 0x5214, 0x6277, 0x7256,
    0xB5EA, 0xA5CB, 0x95A8, 0x8589, 0xF56E, 0xE54F, 0xD52C, 0xC50D, 0x34E2, 0x24C3,
    0x14A0, 0x0481, 0x7466, 0x6447, 0x5424, 0x4405, 0xA7DB, 0xB7FA, 0x8799, 0x97B8,
    0xE75F, 0xF77E, 0xC71D, 0xD73C, 0x26D3, 0x36F2, 0x0691, 0x16B0, 0x6657, 0x7676,
    0x4615, 0x5634, 0xD94C, 0xC96D, 0xF90E, 0xE92F, 0x99C8, 0x89E9, 0xB98A, 0xA9AB,
    0x5844, 0x4865, 0x7806, 0x6827, 0x18C0, 0x08E1, 0x3882, 0x28A3, 0xCB7D, 0xDB5C,
    0xEB3F, 0xFB1E, 0x8BF9, 0x9BD8, 0xABBB, 0xBB9A, 0x4A75, 0x5A54, 0x6A37, 0x7A16,
    0x0AF1, 0x1AD0, 0x2AB3, 0x3A92, 0xFD2E, 0xED0F, 0xDD6C, 0xCD4D, 0xBDAA, 0xAD8B,
    0x9DE8, 0x8DC9, 0x7C26, 0x6C07, 0x5C64, 0x4C45, 0x3CA2, 0x2C83, 0x1CE0, 0x0CC1,
    0xEF1F, 0xFF3E, 0xCF5D, 0xDF7C, 0xAF9B, 0xBFBA, 0x8FD9, 0x9FF8, 0x6E17, 0x7E36,
    0x4E55, 0x5E74, 0x2E93, 0x3EB2, 0x0ED1, 0x1EF0,
)


def crc16(data: bytes) -> int:
    cksum = 0
    for byte in data:
        cksum = CRC16_TAB[((cksum >> 8) ^ byte) & 0xFF] ^ ((cksum << 8) & 0xFFFF)
    return cksum & 0xFFFF


def vesc_eid(packet: int, dest_id: int) -> int:
    return FLAG_EFF | ((packet & 0xFF) << 8) | (dest_id & 0xFF)


def decode_vesc_id(can_id: int):
    raw = int(can_id)
    ext = bool(raw & FLAG_EFF) or raw > 0x7FF
    eid = raw & 0x1FFFFFFF
    dest = eid & 0xFF
    packet = (eid >> 8) & 0xFF
    return ext, eid, dest, packet


def build_get_request(vesc_id: int, comm_id: int) -> tuple[int, bytes]:
    if comm_id not in ALLOWED_COMM:
        raise ValueError("REFUSE_NON_READ_COMM")
    payload = bytes((SENDER_ID, 0, comm_id))
    return vesc_eid(CAN_PACKET_PROCESS_SHORT_BUFFER, vesc_id), payload


class LongAssembler:
    def __init__(self):
        self.reset()

    def reset(self):
        self.buf = bytearray(512)
        self.filled = 0
        self.expected = None
        self.crc_ok = False
        self.payload = None
        self.sender = None

    def push(self, can_id: int, data: bytes, length: int | None = None) -> bytes | None:
        payload = bytes(data[: length if length is not None else len(data)])
        ext, _eid, dest, packet = decode_vesc_id(can_id)
        if not ext or dest != SENDER_ID:
            return None
        if packet == CAN_PACKET_FILL_RX_BUFFER and payload:
            offset = payload[0]
            chunk = payload[1:]
            end = offset + len(chunk)
            if end <= len(self.buf):
                self.buf[offset:end] = chunk
                self.filled = max(self.filled, end)
        elif packet == CAN_PACKET_FILL_RX_BUFFER_LONG and len(payload) >= 2:
            offset = (payload[0] << 8) | payload[1]
            chunk = payload[2:]
            end = offset + len(chunk)
            if end <= len(self.buf):
                self.buf[offset:end] = chunk
                self.filled = max(self.filled, end)
        elif packet == CAN_PACKET_PROCESS_RX_BUFFER and len(payload) >= 6:
            self.sender = payload[0]
            length_rx = (payload[2] << 8) | payload[3]
            crc_rx = (payload[4] << 8) | payload[5]
            blob = bytes(self.buf[:length_rx])
            self.expected = length_rx
            self.crc_ok = length_rx <= self.filled and crc16(blob) == crc_rx
            if self.crc_ok:
                self.payload = blob
                return blob
        elif packet == CAN_PACKET_PROCESS_SHORT_BUFFER and len(payload) >= 3:
            self.sender = payload[0]
            blob = payload[2:]
            self.payload = blob
            self.crc_ok = True
            return blob
        return None


def limits_from_parsed(mc: dict | None, app: dict | None) -> dict:
    def take(src, key):
        if not src or key not in src:
            return UNAVAILABLE
        return src[key]

    can_mode = take(app, "can_mode")
    return dict(
        maximum_duty_cycle=take(mc, "l_max_duty"),
        minimum_duty_cycle=take(mc, "l_min_duty"),
        motor_current_max=take(mc, "l_current_max"),
        motor_current_max_brake=take(mc, "l_current_min"),
        battery_current_max=take(mc, "l_in_current_max"),
        battery_regen_current=take(mc, "l_in_current_min"),
        absolute_maximum_current=take(mc, "l_abs_current_max"),
        timeout_msec=take(app, "timeout_msec"),
        timeout_brake_current=take(app, "timeout_brake_current"),
        vesc_id=take(app, "controller_id"),
        can_mode=can_mode,
        can_mode_name=CAN_MODE_NAMES.get(can_mode, UNAVAILABLE) if can_mode != UNAVAILABLE else UNAVAILABLE,
        esc_index=take(app, "uavcan_esc_index"),
    )


def parse_reply(blob: bytes, comm_id: int) -> dict:
    if not blob:
        return dict(ok=False, reason="EMPTY")
    if blob[0] != comm_id:
        return dict(ok=False, reason="UNEXPECTED_PACKET", packet=blob[0])
    body = blob[1:]
    try:
        parsed = parse_mcconf(body) if comm_id == COMM_GET_MCCONF else parse_appconf(body)
    except ValueError as exc:
        return dict(ok=False, reason=str(exc))
    signature = parsed.get("signature")
    expected = MCCONF_SIGNATURE if comm_id == COMM_GET_MCCONF else APPCONF_SIGNATURE
    if signature != expected:
        return dict(ok=False, reason="BAD_SIGNATURE", signature=signature)
    if parsed.get("_consumed") != parsed.get("_length"):
        return dict(ok=False, reason="LENGTH_MISMATCH", consumed=parsed.get("_consumed"), length=parsed.get("_length"))
    return dict(ok=True, parsed=parsed)


class ConfReader:
    def __init__(self, result_path=RESULT_PATH, marker=MARKER, clock=time.monotonic, timeout_s=4.0):
        self.result_path = result_path
        self.marker = marker
        self.clock = clock
        self.timeout_s = timeout_s
        self.assembler = LongAssembler()
        self.index = 0
        self.waiting = False
        self.deadline = None
        self.started = False
        self.finished = os.path.isfile(result_path)
        self.sent = []
        self.replies = {}
        self.motor_commands_sent = 0
        self.write_commands_sent = 0

    def observe_mavlink(self, msg) -> None:
        if self.finished or not self.waiting:
            return
        can_id = getattr(msg, "id", None)
        data = getattr(msg, "data", None)
        length = getattr(msg, "len", None)
        if can_id is None or data is None:
            return
        blob = self.assembler.push(can_id, data, length)
        if blob is None:
            return
        side, vesc_id, comm_id = REQUESTS[self.index]
        parsed = parse_reply(blob, comm_id)
        self.replies[(side, comm_id)] = dict(
            vesc_id=vesc_id,
            comm_id=comm_id,
            sender=self.assembler.sender,
            crc_ok=self.assembler.crc_ok,
            **parsed,
        )
        self.waiting = False
        self.index += 1

    def _send(self, fd, encoder, vesc_id: int, comm_id: int) -> None:
        if comm_id not in ALLOWED_COMM:
            raise ValueError("REFUSE_NON_READ_COMM")
        can_id, payload = build_get_request(vesc_id, comm_id)
        data = list(payload) + [0] * (8 - len(payload))
        msg = encoder.can_frame_encode(1, 1, CAN1_BUS, len(payload), can_id, data)
        os.write(fd, msg.pack(encoder))
        self.sent.append(dict(vesc_id=vesc_id, comm_id=comm_id, can_id=can_id, bus=CAN1_BUS))

    def _write_result(self, status: str) -> None:
        drives = {}
        for side, vesc_id in (("left", 2), ("right", 1)):
            mc = self.replies.get((side, COMM_GET_MCCONF), {})
            app = self.replies.get((side, COMM_GET_APPCONF), {})
            limits = limits_from_parsed(mc.get("parsed") if mc.get("ok") else None,
                                        app.get("parsed") if app.get("ok") else None)
            drives[side] = dict(
                vesc_id_requested=vesc_id,
                mcconf_ok=bool(mc.get("ok")),
                appconf_ok=bool(app.get("ok")),
                mcconf_reason=mc.get("reason"),
                appconf_reason=app.get("reason"),
                mcconf_consumed=mc.get("consumed"),
                mcconf_length=mc.get("length"),
                appconf_consumed=app.get("consumed"),
                appconf_length=app.get("length"),
                limits=limits,
            )
        result = dict(
            status=status,
            sole_serial_owner=True,
            second_serial_owner=False,
            path="owner_fd_ttyACM1",
            can_forward_bus=1,
            can_frame_bus=CAN1_BUS,
            sender_id=SENDER_ID,
            sent=self.sent,
            motor_commands_sent=self.motor_commands_sent,
            write_commands_sent=self.write_commands_sent,
            left=drives["left"],
            right=drives["right"],
        )
        directory = os.path.dirname(self.result_path)
        os.makedirs(directory, exist_ok=True)
        tmp = self.result_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, self.result_path)
        self.finished = True

    def tick(self, fd, encoder, *, hold, disarmed, stop_latch, inhibit) -> None:
        if self.finished:
            return
        safe = bool(hold and disarmed and stop_latch and inhibit and os.path.isfile(self.marker))
        if not safe:
            return
        now = self.clock()
        if self.waiting:
            if self.deadline is not None and now >= self.deadline:
                side, vesc_id, comm_id = REQUESTS[self.index]
                self.replies[(side, comm_id)] = dict(
                    vesc_id=vesc_id, comm_id=comm_id, ok=False, reason="TIMEOUT"
                )
                self.waiting = False
                self.index += 1
            return
        if self.index >= len(REQUESTS):
            ok = all(
                self.replies.get((side, comm), {}).get("ok")
                for side, _vid, comm in REQUESTS
            )
            self._write_result("OK" if ok else "PARTIAL")
            return
        _side, vesc_id, comm_id = REQUESTS[self.index]
        self.assembler.reset()
        self._send(fd, encoder, vesc_id, comm_id)
        self.waiting = True
        self.deadline = now + self.timeout_s
        self.started = True
