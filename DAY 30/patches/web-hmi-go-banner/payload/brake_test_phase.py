"""Authoritative WEB physical-test phase for HMI GO gating.

Recorder writes /run/ugv-day30-brake-test.json; Owner/HMI read it.
Does not change Lua, lease, or absolute RELEASE window timers.
APPLY/STOP are never gated by this module.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

PHASE_PATH = Path('/run/ugv-day30-brake-test.json')
ACTIVE_PHASES = frozenset({
    'WAIT_START', 'GO_OPEN', 'RELEASE_ACTIVE', 'RECORDING', 'DONE', 'ABORTED',
})
# New RELEASE accepted by GO gate only while GO_OPEN. RELEASE_ACTIVE keeps
# other blockers (already requested); do not re-apply GO_CLOSED.
GO_GATE_OPEN = frozenset({'GO_OPEN', 'RELEASE_ACTIVE'})
GO_BLOCKER = 'BRAKE_TEST_GO_CLOSED'


def read_phase(path=PHASE_PATH):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get('phase') not in ACTIVE_PHASES:
        return None
    return data


def go_release_blocker(data):
    """Blocker for a new RELEASE when a scheduled test is armed and GO is closed."""
    if not data:
        return None
    phase = data.get('phase')
    if phase in GO_GATE_OPEN:
        return None
    if phase in ACTIVE_PHASES:
        return GO_BLOCKER
    return None


def enrich_web_brake(status, data, now):
    """Attach test_* countdown fields; overlay GO blocker onto release_blocker only."""
    if not isinstance(status, dict):
        return status
    if not data:
        status.setdefault('test_phase', None)
        status.setdefault('test_reason', None)
        status.setdefault('go_remaining_s', None)
        status.setdefault('record_remaining_s', None)
        return status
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
    gate = go_release_blocker(data)
    if gate is not None and status.get('release_blocker') is None:
        status['release_blocker'] = gate
    return status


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


def write_phase(phase, *, go_unix=None, reason=None, record_until_unix=None,
                path=PHASE_PATH, clock=time.time):
    if phase not in ACTIVE_PHASES:
        raise ValueError('invalid test phase')
    prior = read_phase(path) or {}
    body = {
        'phase': phase,
        'go_unix': go_unix if go_unix is not None else prior.get('go_unix'),
        'reason': reason,
        'record_until_unix': record_until_unix,
        'updated_unix': float(clock()),
    }
    _atomic_write(path, (json.dumps(body, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
    return body


def clear_phase(path=PHASE_PATH):
    try:
        Path(path).unlink()
    except FileNotFoundError:
        return
    except OSError:
        # Fall back to idle marker so readers stop gating RELEASE.
        _atomic_write(path, b'{"phase":null}\n')
