"""Short confirmed traction permit wire UGVTRPRM01.

Replaces continuous UGVSTOPC1=1 as motion authority during an admitted session.
Value is remaining window ms in [1, PERMIT_MAX_MS]. Missing/stale permit is not
permission. Active UGVSTOPC1=1, trusted inhibit, and link loss still cut traction.
Does not open a serial port, ARM, RELEASE, or raise VESC limits.
"""
from __future__ import annotations

import struct
import time

try:
    from .wire import (
        CutoffRefused,
        MAVLINK2_MAGIC,
        NAMED_VALUE_INT_CRC_EXTRA,
        NAMED_VALUE_INT_ID,
        OWNER_COMP,
        OWNER_SYS,
        OwnerEncoder,
        PAYLOAD_LEN,
        write_owner_fd,
        x25_crc,
    )
except ImportError:
    from wire import (
        CutoffRefused,
        MAVLINK2_MAGIC,
        NAMED_VALUE_INT_CRC_EXTRA,
        NAMED_VALUE_INT_ID,
        OWNER_COMP,
        OWNER_SYS,
        OwnerEncoder,
        PAYLOAD_LEN,
        write_owner_fd,
        x25_crc,
    )

WIRE_NAME = b'UGVTRPRM01'
START_WIRE = b'UGVTRST001'
PERMIT_MAX_MS = 5000
PERMIT_DEFAULT_MS = 1000
LEASE_S = 0.350


class PermitRefused(ValueError):
    pass


def pack_permit(remain_ms: int, *, now_s: float = 0.0, encoder=None, start=False) -> bytes:
    if not isinstance(remain_ms, int) or isinstance(remain_ms, bool):
        raise PermitRefused('PERMIT_NOT_INT')
    if remain_ms < 1 or remain_ms > PERMIT_MAX_MS:
        raise PermitRefused('PERMIT_WINDOW')
    link = encoder if isinstance(encoder, OwnerEncoder) else OwnerEncoder(encoder)
    link.sync_from_peer()
    sent_ms = int(now_s * 1000) & 0xFFFFFFFF
    name = START_WIRE if start else WIRE_NAME
    payload = struct.pack('<I i 10s', sent_ms, int(remain_ms), name)
    header = bytes((
        MAVLINK2_MAGIC,
        PAYLOAD_LEN,
        0,
        0,
        link.seq,
        link.srcSystem,
        link.srcComponent,
        NAMED_VALUE_INT_ID & 0xFF,
        (NAMED_VALUE_INT_ID >> 8) & 0xFF,
        (NAMED_VALUE_INT_ID >> 16) & 0xFF,
    ))
    crc = x25_crc(header[1:] + payload + bytes((NAMED_VALUE_INT_CRC_EXTRA,)))
    link.bump()
    return header + payload + struct.pack('<H', crc)


def decode_permit(packet: bytes) -> dict:
    if not isinstance(packet, (bytes, bytearray)) or len(packet) != 12 + PAYLOAD_LEN:
        raise PermitRefused('WIRE_PARSE')
    magic, length = packet[0], packet[1]
    msgid = packet[7] | (packet[8] << 8) | (packet[9] << 16)
    payload = packet[10:10 + PAYLOAD_LEN]
    crc_wire = struct.unpack('<H', packet[10 + PAYLOAD_LEN:])[0]
    if magic != MAVLINK2_MAGIC or length != PAYLOAD_LEN or msgid != NAMED_VALUE_INT_ID:
        raise PermitRefused('NOT_NAMED_VALUE_INT')
    crc = x25_crc(packet[1:10] + payload + bytes((NAMED_VALUE_INT_CRC_EXTRA,)))
    if crc != crc_wire:
        raise PermitRefused('WIRE_CRC')
    sent_ms, value, name = struct.unpack('<I i 10s', payload)
    wire = name.split(b'\x00', 1)[0]
    if wire not in (WIRE_NAME, START_WIRE):
        raise PermitRefused('WIRE_NAME')
    if value < 1 or value > PERMIT_MAX_MS:
        raise PermitRefused('PERMIT_WINDOW')
    return {
        'sys': int(packet[5]),
        'comp': int(packet[6]),
        'msgid': int(msgid),
        'name': wire,
        'value': int(value),
        'sent_ms': int(sent_ms),
    }


def absolute_cut_reasons(ctx: dict | None) -> list[str]:
    """Unconditional cut: STOP, inhibit, link-loss signals, fault, auto-resume."""
    ctx = ctx if isinstance(ctx, dict) else {}
    reasons: list[str] = []
    if ctx.get('stop_latch') is not False:
        reasons.append('STOP')
    if ctx.get('inhibit') is not False:
        reasons.append('INHIBIT')
    if ctx.get('emergency_stop') is True:
        reasons.append('EMERGENCY_STOP')
    if ctx.get('owner_fresh') is not True:
        reasons.append('OWNER_STALE')
    if ctx.get('fault') is not False:
        reasons.append('FAULT')
    if ctx.get('auto_resume') is True:
        reasons.append('AUTO_RESUME_FORBIDDEN')
    if ctx.get('rc_fresh') is not True:
        reasons.append('RC_LOST')
    if ctx.get('heartbeat_fresh') is not True or ctx.get('telemetry_fresh') is not True:
        reasons.append('FC_TELEMETRY_LOST')
    if ctx.get('movement_permission') is not True:
        reasons.append('MOVEMENT_PERMISSION')
    if ctx.get('gpio17_released') is not True or ctx.get('gpio17_fresh') is not True:
        reasons.append('GPIO17_STOP')
    return reasons


class TractionPermitSession:
    """In-memory operator session; only the machine heartbeat has an expiry."""

    def __init__(self, *, window_ms: int = int(LEASE_S * 1000), clock=time.monotonic):
        self.window_ms = max(1, min(int(window_ms), int(LEASE_S * 1000)))
        self.clock = clock
        self.active = False
        self.last_reason = ''
        self.started_at = None
        self.session_id = 0
        self.last_sent_at = None
        self.operator_restart_required = False

    def status(self) -> dict:
        return {
            'active': self.active,
            'window_ms': self.window_ms,
            'last_reason': self.last_reason,
            'operator_restart_required': self.operator_restart_required,
            'started_at': self.started_at,
            'wire': WIRE_NAME.decode(),
            'auto_resume': False,
        }

    def start(self, *, operator_command: bool = False) -> dict:
        if operator_command is not True:
            raise PermitRefused('OPERATOR_COMMAND_REQUIRED')
        if self.active:
            raise PermitRefused('PERMIT_ALREADY_ACTIVE')
        self.active = True
        self.started_at = self.clock()
        self.session_id = max(self.session_id + 1, int(self.started_at * 1000))
        self.last_sent_at = None
        self.last_reason = 'STARTED'
        self.operator_restart_required = False
        return self.status()

    def stop(self, reason: str = 'STOP') -> dict:
        self.active = False
        self.last_sent_at = None
        self.last_reason = str(reason)
        self.operator_restart_required = True
        return self.status()

    def emergency_stop(self, reason: str = 'EMERGENCY_STOP') -> dict:
        return self.stop(reason)

    def remaining_ms(self) -> int:
        if not self.active:
            return 0
        reference = self.started_at if self.last_sent_at is None else self.last_sent_at
        if not 0 <= self.clock() - reference < self.window_ms / 1000:
            self.stop('OWNER_PERMIT_WATCHDOG')
            return 0
        return self.window_ms

    def note_transmitted(self) -> None:
        if self.active:
            self.last_sent_at = self.clock()

    def suppress_cutoff_tx(self, ctx: dict | None = None) -> bool:
        return not absolute_cut_reasons(ctx) and self.remaining_ms() > 0


def write_permit(fd, remain_ms: int, *, now_s: float = 0.0, encoder=None, write=None) -> int:
    packet = pack_permit(remain_ms, now_s=now_s, encoder=encoder)
    result = write_owner_fd(fd, packet, write=write)
    return int(result or 0)
