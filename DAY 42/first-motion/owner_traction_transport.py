"""Owner production traction transport for Pixhawk + VESC C/D.

Serializes LinearMotionController duty onto the existing Owner NAMED_VALUE_INT
link (sys 255, comp 190, msgid 252). That is the same encoder and message
family as UGVBRAKE03 / UGVWEBMAN1. Value is milliduty = duty * 10000 so ±0.02
survives the int32 field.

Does not open a serial port, does not ARM, does not RELEASE, does not raise
the duty limit, and does not send RC_CHANNELS_OVERRIDE (RC_OPTIONS bit 1).
Physical CAN is not used. Steering is not encoded; Lua applies throttle only.
"""
from __future__ import annotations

import math
import os
import struct
import sys
import time
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
_LINEAR = _ROOT / 'DAY 34' / 'patches' / 'linear-motion'
if str(_LINEAR) not in sys.path:
    sys.path.insert(0, str(_LINEAR))

from linear_controller import VESC_DUTY_LIMIT  # noqa: E402

# Existing Owner encoder identity (brake_link.py, web_manual_link.py).
OWNER_SYS = 255
OWNER_COMP = 190
NAMED_VALUE_INT_ID = 252
# 10-byte NAMED_VALUE_INT name. Parallel to UGVWEBMAN1 on the same msgid.
WIRE_NAME = b'UGVTRACTN1'
DUTY_SCALE = 10000
MAX_MILLI = 200  # 0.02 * 10000. Reject anything outside this.
LEASE_S = 0.350
SOURCE = 'AUTO'
# mavlink_msg_named_value_int.h CRC_EXTRA. Same message brake_link.py packs.
NAMED_VALUE_INT_CRC_EXTRA = 44
MAVLINK2_MAGIC = 0xFD
PAYLOAD_LEN = 18


class TractionRefused(ValueError):
    pass


def milliduty(duty: float) -> int:
    """Map signed VESC duty to the int32 milliduty field. Does not raise the cap."""
    if VESC_DUTY_LIMIT != 0.02:
        raise TractionRefused('DUTY_LIMIT_CHANGED')
    if not isinstance(duty, (int, float)) or isinstance(duty, bool) or not math.isfinite(duty):
        raise TractionRefused('DUTY_NOT_FINITE')
    if abs(duty) > VESC_DUTY_LIMIT + 1e-12:
        raise TractionRefused('DUTY_LIMIT')
    milli = int(round(float(duty) * DUTY_SCALE))
    if milli < -MAX_MILLI or milli > MAX_MILLI:
        raise TractionRefused('DUTY_LIMIT')
    return milli


def duty_from_milli(milli: int) -> float:
    if not isinstance(milli, int) or isinstance(milli, bool):
        raise TractionRefused('MILLI_NOT_INT')
    if milli < -MAX_MILLI or milli > MAX_MILLI:
        raise TractionRefused('DUTY_LIMIT')
    return milli / float(DUTY_SCALE)


def x25_crc(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        tmp = byte ^ (crc & 0xFF)
        tmp ^= (tmp << 4) & 0xFF
        crc = ((crc >> 8) ^ (tmp << 8) ^ (tmp << 3) ^ (tmp >> 4)) & 0xFFFF
    return crc


class OwnerEncoder:
    """Same identity brake_link uses: sys 255, comp 190, incrementing seq.

    When wrapped around the production pymavlink encoder, seq is shared so
    brake NAMED_VALUE_INT and traction milliduty stay on one stream.
    """

    def __init__(self, encoder=None):
        peer = encoder
        if isinstance(encoder, OwnerEncoder):
            peer = encoder._peer
        self._peer = peer if peer is not None and not isinstance(peer, OwnerEncoder) else None
        src = encoder if encoder is not None else None
        self.seq = int(getattr(src, 'seq', 0) or 0) % 256
        self.srcSystem = int(getattr(src, 'srcSystem', OWNER_SYS) or OWNER_SYS)
        self.srcComponent = int(getattr(src, 'srcComponent', OWNER_COMP) or OWNER_COMP)
        if self.srcSystem != OWNER_SYS or self.srcComponent != OWNER_COMP:
            raise TractionRefused('OWNER_ENCODER_IDENTITY')

    def sync_from_peer(self) -> None:
        if self._peer is None:
            return
        self.seq = int(getattr(self._peer, 'seq', self.seq) or 0) % 256

    def bump(self) -> None:
        self.seq = (self.seq + 1) % 256
        if self._peer is not None:
            self._peer.seq = self.seq


def owner_encoder(encoder=None):
    if isinstance(encoder, OwnerEncoder):
        return encoder
    return OwnerEncoder(encoder)


def write_owner_fd(fd, packet, write=None):
    """Write onto the existing Owner descriptor. Does not open a port."""
    if write is not None:
        return write(fd, packet)
    if isinstance(fd, int):
        return os.write(fd, packet)
    if fd is None:
        return None
    if hasattr(fd, 'write'):
        return fd.write(packet)
    raise TractionRefused('NO_OWNER_FD')


def pack_milliduty(milli: int, *, now_s: float = 0.0, encoder=None) -> bytes:
    if milli < -MAX_MILLI or milli > MAX_MILLI:
        raise TractionRefused('DUTY_LIMIT')
    link = owner_encoder(encoder)
    link.sync_from_peer()
    sent_ms = int(now_s * 1000) & 0xffffffff
    name = WIRE_NAME[:10].ljust(10, b'\x00')
    payload = struct.pack('<I i 10s', sent_ms, int(milli), name)
    if len(payload) != PAYLOAD_LEN:
        raise TractionRefused('WIRE_PACK')
    msgid = NAMED_VALUE_INT_ID
    header = bytes((
        MAVLINK2_MAGIC,
        PAYLOAD_LEN,
        0,
        0,
        link.seq,
        link.srcSystem,
        link.srcComponent,
        msgid & 0xFF,
        (msgid >> 8) & 0xFF,
        (msgid >> 16) & 0xFF,
    ))
    crc = x25_crc(header[1:] + payload + bytes((NAMED_VALUE_INT_CRC_EXTRA,)))
    link.bump()
    return header + payload + struct.pack('<H', crc)


def decode_named_value_int(packet: bytes):
    """Decode a MAVLink2 NAMED_VALUE_INT wire frame."""
    if not isinstance(packet, (bytes, bytearray)) or len(packet) != 12 + PAYLOAD_LEN:
        raise TractionRefused('WIRE_PARSE')
    magic, length, incompat, compat, seq, sysid, compid = packet[:7]
    msgid = packet[7] | (packet[8] << 8) | (packet[9] << 16)
    payload = packet[10:10 + PAYLOAD_LEN]
    crc_wire = struct.unpack('<H', packet[10 + PAYLOAD_LEN:])[0]
    if magic != MAVLINK2_MAGIC or length != PAYLOAD_LEN or msgid != NAMED_VALUE_INT_ID:
        raise TractionRefused('NOT_NAMED_VALUE_INT')
    crc = x25_crc(packet[1:10] + payload + bytes((NAMED_VALUE_INT_CRC_EXTRA,)))
    if crc != crc_wire:
        raise TractionRefused('WIRE_CRC')
    sent_ms, value, name = struct.unpack('<I i 10s', payload)
    del sent_ms, seq, incompat, compat
    return {
        'sys': int(sysid),
        'comp': int(compid),
        'msgid': int(msgid),
        'name': name.split(b'\x00', 1)[0],
        'value': int(value),
        'type': 'NAMED_VALUE_INT',
    }


def evaluate_gates(ctx: dict | None) -> list[str]:
    """Fail-closed traction gates. STOP and cutoff are first. Sending zero is still allowed."""
    ctx = ctx if isinstance(ctx, dict) else {}
    reasons: list[str] = []
    if ctx.get('stop') is not False:
        reasons.append('STOP')
    if ctx.get('cutoff_active') is not False:
        reasons.append('STOP_CUTOFF')
    if ctx.get('owner_fresh') is not True:
        reasons.append('OWNER_LOST')
    if ctx.get('rc_fresh') is not True:
        reasons.append('RC_LOST')
    if ctx.get('heartbeat_fresh') is not True:
        reasons.append('STALE_HEARTBEAT')
    if ctx.get('pose_fresh') is not True:
        reasons.append('STALE_OPTICAL_POSE')
    if ctx.get('movement_permission') is not True:
        reasons.append('MOVEMENT_PERMISSION')
    if ctx.get('inhibit') is not False:
        reasons.append('INHIBIT')
    if ctx.get('fault') is True:
        reasons.append('FAULT')
    if ctx.get('telemetry_fresh') is not True:
        reasons.append('TELEMETRY_LOST')
    if ctx.get('mode') == 0:
        reasons.append('NATIVE_MANUAL_THROTTLE_PATH')
    elif ctx.get('mode') != 15:
        reasons.append('GUIDED_REQUIRED')
    brake = ctx.get('brake_physical')
    if brake in (None, '', 'UNKNOWN'):
        reasons.append('BRAKE_UNCONFIRMED')
    if ctx.get('brake_observation') != 'OPERATOR_PHYSICAL':
        reasons.append('BRAKE_UNCONFIRMED')
    if ctx.get('pwm_is_proof') is True or ctx.get('ack_is_proof') is True:
        reasons.append('BRAKE_UNCONFIRMED')
    if ctx.get('steering') not in (None, 0, 0.0):
        reasons.append('TURN_FORBIDDEN')
    return reasons


def motion_brake_ok(ctx: dict | None) -> bool:
    """Non-zero traction requires a confirmed released/ready mechanical state."""
    ctx = ctx if isinstance(ctx, dict) else {}
    if ctx.get('brake_observation') != 'OPERATOR_PHYSICAL':
        return False
    if ctx.get('pwm_is_proof') is True or ctx.get('ack_is_proof') is True:
        return False
    return ctx.get('brake_physical') in ('RELEASED', 'READY')


def drive_feedback(snapshot, stopped_after=None):
    if not isinstance(snapshot, dict) or snapshot.get('source') != 'vesc.RTData':
        return 'VESC_RTDATA_UNAVAILABLE', False
    stopped = True
    for side, identity in (('left', 2), ('right', 1)):
        drive = snapshot.get(side)
        if (not isinstance(drive, dict) or drive.get('state') != 'FRESH'
                or drive.get('vesc_id') != identity or drive.get('pwm_is_duty') is not False):
            return 'VESC_RTDATA_UNAVAILABLE', False
        for field in ('age_s', 'duty', 'rpm', 'motor_current_a', 'battery_current_a', 'fault_code'):
            value = drive.get(field)
            if type(value) not in (int, float) or not math.isfinite(value):
                return 'VESC_RTDATA_INCOMPLETE', False
        if not 0 <= drive['age_s'] <= 0.5:
            return 'VESC_RTDATA_STALE', False
        if drive['fault_code'] != 0:
            return 'VESC_FAULT', False
        if abs(drive['duty']) > VESC_DUTY_LIMIT:
            return 'VESC_ACTUAL_DUTY_LIMIT', False
        received = drive.get('received_monotonic_s')
        after_zero = stopped_after is None or (
            type(received) in (int, float) and math.isfinite(received)
            and received > stopped_after
        )
        stopped = stopped and after_zero and drive['rpm'] == 0 and drive['duty'] == 0
    return None, stopped


class OwnerTractionTransport:
    """Writes milliduty NAMED_VALUE_INT frames onto a caller-supplied Owner fd."""

    def __init__(self, encoder=None, write=None):
        if VESC_DUTY_LIMIT != 0.02:
            raise TractionRefused('DUTY_LIMIT_CHANGED')
        self.encoder = owner_encoder(encoder)
        self.write = write
        self.published_bytes = 0
        self.last_milli = 0
        self.last_nonzero_milli = 0
        self.zero_since = None
        self.last_reason = ''
        self.stop_latched = False
        self.real_output_enabled = True

    def latch_stop(self) -> None:
        self.stop_latched = True

    def reset(self) -> None:
        """STOP RESET stays forbidden. Never auto-resumes after STOP."""
        raise TractionRefused('STOP_RESET_FORBIDDEN')

    def publish(self, fd, duty, ctx: dict | None = None) -> dict[str, Any]:
        ctx = ctx if isinstance(ctx, dict) else {}
        cutoff_active = ctx.get('cutoff_active') is not False
        native_manual = ctx.get('mode') == 0
        if (self.stop_latched or ctx.get('stop') is not False or cutoff_active
                or native_manual):
            self.stop_latched = True
            duty = 0.0
            blocks = ['STOP'] if (self.stop_latched and ctx.get('stop') is not False) else []
            if cutoff_active:
                blocks.append('STOP_CUTOFF')
            if native_manual:
                blocks.append('NATIVE_MANUAL_THROTTLE_PATH')
            if not blocks:
                blocks = ['STOP']
        else:
            try:
                milliduty(duty)
            except TractionRefused as exc:
                duty = 0.0
                blocks = [str(exc)]
            else:
                blocks = evaluate_gates(ctx)
                if abs(float(duty)) > 1e-12 and not motion_brake_ok(ctx):
                    blocks.append('BRAKE_UNCONFIRMED')
                feedback_error, drives_stopped = drive_feedback(
                    ctx.get('vesc_rtdata'), self.zero_since,
                )
                if feedback_error and (self.last_milli != 0 or float(duty) != 0):
                    self.latch_stop()
                    blocks.append(feedback_error)
                reversing = (self.last_nonzero_milli * float(duty) < 0
                             or (not self.last_nonzero_milli and float(duty) < 0))
                if reversing and (ctx.get('stop_confirmed') is not True or not drives_stopped
                                  or (self.last_nonzero_milli and self.zero_since is None)):
                    blocks.append('WAIT_STOP_BEFORE_REVERSAL')
                    duty = 0.0
                if ctx.get('direction') not in (None, 'HOLD', 'FORWARD', 'REVERSE'):
                    blocks.append('TURN_FORBIDDEN')
                    duty = 0.0
        if blocks:
            duty = 0.0
        try:
            milli = milliduty(duty)
        except TractionRefused as exc:
            self.published_bytes = 0
            self.last_reason = str(exc)
            return self._result(False, 0, [str(exc)], 0.0)
        if fd is None and self.write is None:
            self.published_bytes = 0
            self.last_milli = milli
            self.last_reason = blocks[0] if blocks else 'NO_OWNER_FD'
            return self._result(False, 0, blocks or ['NO_OWNER_FD'], duty_from_milli(milli))
        packet = pack_milliduty(milli, now_s=float(ctx.get('now_s') or 0.0), encoder=self.encoder)
        try:
            written = write_owner_fd(fd, packet, write=self.write)
        except TractionRefused as exc:
            self.published_bytes = 0
            self.last_reason = str(exc)
            return self._result(False, 0, [str(exc)], 0.0)
        if written is None:
            self.published_bytes = 0
            self.last_milli = milli
            self.last_reason = blocks[0] if blocks else 'NO_OWNER_FD'
            return self._result(False, 0, blocks or ['NO_OWNER_FD'], duty_from_milli(milli))
        if written != len(packet):
            self.published_bytes = 0
            self.last_reason = 'PARTIAL_WRITE'
            return self._result(False, 0, ['PARTIAL_WRITE'], 0.0)
        self.published_bytes = len(packet)
        if milli:
            self.last_nonzero_milli = milli
            self.zero_since = None
        elif self.zero_since is None:
            self.zero_since = time.monotonic()
        self.last_milli = milli
        self.last_reason = blocks[0] if blocks else ''
        return self._result(True, len(packet), blocks, duty_from_milli(milli), packet=packet)

    def _result(self, written, nbytes, blocks, duty, packet=None):
        return {
            'written': written,
            'bytes': nbytes,
            'reason': blocks[0] if blocks else '',
            'blocks': list(blocks),
            'milliduty': self.last_milli,
            'duty': duty,
            'real_output_enabled': written and not blocks and self.last_milli != 0,
            'mock': False,
            'wire_name': WIRE_NAME,
            'msgid': NAMED_VALUE_INT_ID,
            'sys': OWNER_SYS,
            'comp': OWNER_COMP,
            'source': SOURCE,
            'packet': packet,
            'auto_resume': False,
        }
