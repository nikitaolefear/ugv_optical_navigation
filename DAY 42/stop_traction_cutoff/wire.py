"""Owner NAMED_VALUE_INT wire for STOP traction cutoff.

Same encoder identity as UGVBRAKE03 / UGVWEBMAN1 / UGVTRACTN1:
sys 255, comp 190, msgid 252. Name UGVSTOPC1. Value 1 means CUTOFF.
Value 0 is never treated as permission by itself. Missing or stale packets
are CUTOFF. Does not open a serial port.
"""
from __future__ import annotations

import os
import struct

OWNER_SYS = 255
OWNER_COMP = 190
NAMED_VALUE_INT_ID = 252
WIRE_NAME = b'UGVSTOPC1'
CUTOFF = 1
LEASE_S = 0.350
NAMED_VALUE_INT_CRC_EXTRA = 44
MAVLINK2_MAGIC = 0xFD
PAYLOAD_LEN = 18


class CutoffRefused(ValueError):
    pass


def x25_crc(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        tmp = byte ^ (crc & 0xFF)
        tmp ^= (tmp << 4) & 0xFF
        crc = ((crc >> 8) ^ (tmp << 8) ^ (tmp << 3) ^ (tmp >> 4)) & 0xFFFF
    return crc


class OwnerEncoder:
    def __init__(self, encoder=None):
        src = encoder if encoder is not None else None
        self.seq = int(getattr(src, 'seq', 0) or 0) % 256
        self.srcSystem = int(getattr(src, 'srcSystem', OWNER_SYS) or OWNER_SYS)
        self.srcComponent = int(getattr(src, 'srcComponent', OWNER_COMP) or OWNER_COMP)
        if self.srcSystem != OWNER_SYS or self.srcComponent != OWNER_COMP:
            raise CutoffRefused('OWNER_ENCODER_IDENTITY')
        self._peer = src if src is not None and src is not self else None

    def sync_from_peer(self) -> None:
        if self._peer is None:
            return
        self.seq = int(getattr(self._peer, 'seq', self.seq) or 0) % 256

    def bump(self) -> None:
        self.seq = (self.seq + 1) % 256
        if self._peer is not None:
            self._peer.seq = self.seq


def pack_cutoff(value: int = CUTOFF, *, now_s: float = 0.0, encoder=None) -> bytes:
    if value != CUTOFF:
        raise CutoffRefused('CUTOFF_VALUE')
    link = encoder if isinstance(encoder, OwnerEncoder) else OwnerEncoder(encoder)
    link.sync_from_peer()
    sent_ms = int(now_s * 1000) & 0xFFFFFFFF
    name = WIRE_NAME[:10].ljust(10, b'\x00')
    payload = struct.pack('<I i 10s', sent_ms, int(value), name)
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


def decode_cutoff(packet: bytes) -> dict:
    if not isinstance(packet, (bytes, bytearray)) or len(packet) != 12 + PAYLOAD_LEN:
        raise CutoffRefused('WIRE_PARSE')
    magic, length = packet[0], packet[1]
    msgid = packet[7] | (packet[8] << 8) | (packet[9] << 16)
    payload = packet[10:10 + PAYLOAD_LEN]
    crc_wire = struct.unpack('<H', packet[10 + PAYLOAD_LEN:])[0]
    if magic != MAVLINK2_MAGIC or length != PAYLOAD_LEN or msgid != NAMED_VALUE_INT_ID:
        raise CutoffRefused('NOT_NAMED_VALUE_INT')
    crc = x25_crc(packet[1:10] + payload + bytes((NAMED_VALUE_INT_CRC_EXTRA,)))
    if crc != crc_wire:
        raise CutoffRefused('WIRE_CRC')
    sent_ms, value, name = struct.unpack('<I i 10s', payload)
    return {
        'sys': int(packet[5]),
        'comp': int(packet[6]),
        'msgid': int(msgid),
        'name': name.split(b'\x00', 1)[0],
        'value': int(value),
        'sent_ms': int(sent_ms),
    }


def write_owner_fd(fd, packet, write=None):
    if write is not None:
        return write(fd, packet)
    if isinstance(fd, int):
        return os.write(fd, packet)
    if fd is None:
        return None
    if hasattr(fd, 'write'):
        return fd.write(packet)
    raise CutoffRefused('NO_OWNER_FD')
