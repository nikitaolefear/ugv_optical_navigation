"""Known Lua identity on existing Pixhawk + Rover 4.7.2 MAVFTP.

Uses the same read-only opcodes as DAY 41 full_fc_readback: ListDirectory 3,
OpenFileRO 4, ReadFile 5, CalcFileCRC32 14. This module does not open serial.
Callers supply listing records and GET bytes already read from the FC.

Listed known-file identity is not executable inventory. Rover 4.7.2 can
autoload names MAVFTP omits. Without an SD reader that inventory stays
UNPROVABLE. This evaluator never returns executable inventory PASS.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path
from zlib import crc32

_DAY41 = Path(__file__).resolve().parents[2] / 'DAY 41'
if str(_DAY41) not in sys.path:
    sys.path.insert(0, str(_DAY41))

import lua_directory_completeness as completeness  # noqa: E402

# Accepted WEB MANUAL hashes from DAY 41 full_fc_readback.FILES.
# Observability candidate 626683d9… is not this set.
KNOWN_FILES = {
    '/APM/scripts/ugv_brake.lua':
        'e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7',
    '/APM/scripts/modules/rc_arbiter.lua':
        '21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946',
    '/APM/scripts/modules/web_manual_command.lua':
        '727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d',
}
FTP_READONLY = (1, 3, 4, 5, 14)
SCR_LD_CHECKSUM_IS_INVENTORY = False


def ardupilot_crc(data: bytes) -> int:
    return crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_identity(path: str, data: bytes, *, expected: str | None = None,
                  remote_crc32=None) -> dict:
    digest = sha256_hex(data)
    wanted = expected if expected is not None else KNOWN_FILES.get(path)
    crc_ok = None
    if remote_crc32 is not None:
        crc_ok = int(remote_crc32) == ardupilot_crc(data)
    matched = wanted is not None and digest == wanted
    if crc_ok is False:
        matched = False
    return {
        'path': path,
        'sha256': digest,
        'matches_candidate': matched,
        'crc32_ok': crc_ok,
        'size': len(data),
    }


def evaluate(*, scripts=None, modules=None, files=None, scr_ld_checksum=None,
             profile_confirmed=None) -> dict:
    """Split listed identity from executable inventory. Never merges them."""
    listed = completeness.listed_inventory_status(scripts or [], modules or [])
    got = {}
    for path, payload in (files or {}).items():
        if isinstance(payload, bytes):
            got[path] = file_identity(path, payload)
        elif isinstance(payload, dict) and isinstance(payload.get('bytes'), bytes):
            got[path] = file_identity(
                path, payload['bytes'],
                expected=payload.get('expected'),
                remote_crc32=payload.get('crc32'),
            )
        elif isinstance(payload, dict):
            digest = payload.get('sha256')
            wanted = payload.get('expected', KNOWN_FILES.get(path))
            got[path] = {
                'path': path,
                'sha256': digest,
                'matches_candidate': digest == wanted,
                'crc32_ok': payload.get('crc32_ok'),
                'size': payload.get('size'),
            }
    identity = completeness.known_three_identity_status(got)
    executable = completeness.complete_executable_inventory_status()
    profile = completeness.active_runtime_profile_status(profile_confirmed is True)
    checksum = {
        'evidence': 'SCR_LD_CHECKSUM',
        'status': 'NOT_INVENTORY',
        'value': scr_ld_checksum,
        'note': 'Required-value parameter, not a live listing of autoloaded files.',
    }
    forbidden = completeness.merge_forbidden(listed, identity, executable, profile)
    known_pass = listed['status'] == 'PASS' and identity['status'] == 'PASS'
    overall = 'LISTED_KNOWN_IDENTITY_PASS' if known_pass else 'LISTED_KNOWN_IDENTITY_FAIL'
    return {
        'listed_known_identity': overall,
        'listed_directory': listed,
        'known_three_identity': identity,
        'executable_inventory': executable,
        'scr_ld_checksum': checksum,
        'active_runtime_profile': profile,
        'merge_forbidden': forbidden,
        'complete_executable_inventory_pass': False,
        'ftp_readonly_opcodes': FTP_READONLY,
        'sd_removal_required_for_inventory': True,
        'sd_reader_present': False,
        'note': (
            'Known-file GET/CRC on the three WEB MANUAL scripts is not a complete '
            'executable inventory. Rover 4.7.2 can autoload names MAVFTP omits.'
        ),
    }


def refuse_inventory_promotion(result: dict) -> dict:
    """Callers may not promote listed identity into executable inventory PASS."""
    if result.get('complete_executable_inventory_pass') is True:
        raise RuntimeError('FALSE_LUA_INVENTORY_PASS')
    if result.get('executable_inventory', {}).get('status') == 'PASS':
        raise RuntimeError('FALSE_LUA_INVENTORY_PASS')
    return result
