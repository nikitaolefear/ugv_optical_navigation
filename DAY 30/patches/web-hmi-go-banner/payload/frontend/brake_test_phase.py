"""Authoritative WEB physical-test phase for HMI GO gating.

Recorder arms a test_id and heartbeats /run/ugv-day30-brake-test.json.
Owner/HMI gate RELEASE on armed+valid+fresh phase; APPLY/STOP are never gated.
Missing/corrupt/stale/mismatched phase while armed blocks RELEASE.
Does not change Lua, lease, or absolute RELEASE window timers.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path

PHASE_PATH = Path('/run/ugv-day30-brake-test.json')
ARMED_PATH = Path('/run/ugv-day30-brake-test.armed')
ACTIVE_PHASES = frozenset({
    'WAIT_START', 'GO_OPEN', 'RELEASE_ACTIVE', 'RECORDING', 'DONE', 'ABORTED',
})
# New RELEASE accepted by GO gate only while GO_OPEN. RELEASE_ACTIVE keeps
# other blockers (already requested); do not re-apply GO_CLOSED.
GO_GATE_OPEN = frozenset({'GO_OPEN', 'RELEASE_ACTIVE'})
GO_BLOCKER = 'BRAKE_TEST_GO_CLOSED'
PHASE_INVALID = 'BRAKE_TEST_PHASE_INVALID'
# Recorder must heartbeat updated_unix; crash/hang closes RELEASE.
STALE_S = 2.0


def _atomic_write(path: Path, payload: bytes, mode=0o644):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    os.replace(tmp, path)


def _valid_test_id(value):
    return isinstance(value, str) and 8 <= len(value) <= 80


def read_armed(path=ARMED_PATH):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or not _valid_test_id(data.get('test_id')):
        return None
    return data


def read_phase(path=PHASE_PATH):
    """Return phase dict, or None if missing/corrupt/invalid schema."""
    try:
        raw = Path(path).read_text(encoding='utf-8')
        data = json.loads(raw)
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get('phase') not in ACTIVE_PHASES:
        return None
    if not _valid_test_id(data.get('test_id')):
        return None
    if not isinstance(data.get('updated_unix'), (int, float)):
        return None
    return data


def phase_file_corrupt(path=PHASE_PATH):
    """True when the path exists but cannot be parsed as a valid phase."""
    p = Path(path)
    if not p.is_file():
        return False
    return read_phase(path) is None


def go_release_blocker(now=None, *, phase_path=PHASE_PATH, armed_path=ARMED_PATH, stale_s=STALE_S):
    """Server RELEASE gate. None = GO gate does not block (other blockers may)."""
    if now is None:
        now = time.time()
    armed = read_armed(armed_path)
    data = read_phase(phase_path)
    corrupt = phase_file_corrupt(phase_path)

    if armed is None:
        # No scheduled test: everyday service. Orphan/corrupt file must not open RELEASE.
        if corrupt or (Path(phase_path).is_file() and data is None):
            return PHASE_INVALID
        if data is not None:
            # Phase without armed marker — do not treat as GO_OPEN authority.
            return PHASE_INVALID
        return None

    # Scheduled test armed: missing/corrupt/stale/wrong id → block.
    if data is None or corrupt:
        return PHASE_INVALID
    if data.get('test_id') != armed.get('test_id'):
        return PHASE_INVALID
    updated = data.get('updated_unix')
    if not isinstance(updated, (int, float)) or (float(now) - float(updated)) > float(stale_s):
        return PHASE_INVALID
    phase = data.get('phase')
    if phase in GO_GATE_OPEN:
        return None
    return GO_BLOCKER


def enrich_web_brake(status, data=None, now=None, *, phase_path=PHASE_PATH, armed_path=ARMED_PATH):
    """Attach test_* fields; overlay GO/phase gate onto release_blocker only."""
    if not isinstance(status, dict):
        return status
    if now is None:
        now = time.time()
    if data is None:
        data = read_phase(phase_path)
    armed = read_armed(armed_path)
    status['test_id'] = (data or {}).get('test_id') or (armed or {}).get('test_id')
    if not data:
        status['test_phase'] = None
        status['test_reason'] = None
        status['go_remaining_s'] = None
        status['record_remaining_s'] = None
    else:
        phase = data.get('phase')
        status['test_phase'] = phase
        status['test_reason'] = data.get('reason')
        go_unix = data.get('go_unix')
        if phase == 'WAIT_START' and isinstance(go_unix, (int, float)):
            status['go_remaining_s'] = round(max(0.0, float(go_unix) - float(now)), 3)
        else:
            status['go_remaining_s'] = None
        until = data.get('record_until_unix')
        if phase == 'RECORDING' and isinstance(until, (int, float)):
            status['record_remaining_s'] = round(max(0.0, float(until) - float(now)), 3)
        else:
            status['record_remaining_s'] = None
    gate = go_release_blocker(now, phase_path=phase_path, armed_path=armed_path)
    if gate is not None and status.get('release_blocker') is None:
        status['release_blocker'] = gate
    return status


def write_phase(phase, *, go_unix=None, reason=None, record_until_unix=None,
                test_id=None, path=PHASE_PATH, clock=time.time):
    if phase not in ACTIVE_PHASES:
        raise ValueError('invalid test phase')
    prior = read_phase(path) or {}
    tid = test_id or prior.get('test_id')
    if not _valid_test_id(tid):
        raise ValueError('test_id required')
    body = {
        'phase': phase,
        'test_id': tid,
        'go_unix': go_unix if go_unix is not None else prior.get('go_unix'),
        'reason': reason,
        'record_until_unix': record_until_unix,
        'updated_unix': float(clock()),
    }
    _atomic_write(path, (json.dumps(body, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
    return body


def arm_test(go_unix, *, test_id=None, phase_path=PHASE_PATH, armed_path=ARMED_PATH, clock=time.time):
    """Create armed marker + WAIT_START. Returns test_id."""
    tid = test_id or str(uuid.uuid4())
    if not _valid_test_id(tid):
        raise ValueError('invalid test_id')
    armed = {'test_id': tid, 'go_unix': go_unix, 'armed_unix': float(clock())}
    _atomic_write(armed_path, (json.dumps(armed, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
    write_phase('WAIT_START', go_unix=go_unix, test_id=tid, path=phase_path, clock=clock)
    return tid


def heartbeat(path=PHASE_PATH, clock=time.time):
    """Refresh updated_unix for the current phase without changing state."""
    data = read_phase(path)
    if not data:
        return None
    return write_phase(
        data['phase'],
        go_unix=data.get('go_unix'),
        reason=data.get('reason'),
        record_until_unix=data.get('record_until_unix'),
        test_id=data.get('test_id'),
        path=path,
        clock=clock,
    )


def clear_phase(path=PHASE_PATH, armed_path=ARMED_PATH, phase_path=None):
    if phase_path is not None:
        path = phase_path
    for target in (path, armed_path):
        try:
            Path(target).unlink()
        except FileNotFoundError:
            continue
        except OSError:
            if target == path:
                _atomic_write(path, b'{"phase":null}\n')
