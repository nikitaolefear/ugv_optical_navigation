"""Bind one mission runtime to the Owner process that already exists.

The Owner, telemetry cache, and optical pipeline are the caller's objects.
This module does not construct a reader, open serial, call ExternalNav.tick,
or start a mission. A missing object leaves the runtime unbuilt. Physical
output stays blocked inside OwnerMission.
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-d6'))

from owner_runtime import build_owner_runtime  # noqa: E402

# The one runtime attached in this process. The HMI reads it; it does not
# construct another Owner or another MissionBackend.
existing_runtime = None


def attach_existing_owner_runtime(owner, telemetry, optical, diagnostics=None, clock=None):
    """Return the one runtime for this Owner, or None when an input is absent.

    A second attach on the same Owner fails. Nothing here calls prepare() or
    start(), and nothing here opens a port.
    """
    global existing_runtime
    if owner is None or telemetry is None or optical is None:
        return None
    if getattr(owner, '_mission_runtime', None) is not None or existing_runtime is not None:
        raise RuntimeError('Owner already has a mission runtime')
    runtime = build_owner_runtime(owner, telemetry, optical, diagnostics, clock)
    owner._mission_runtime = runtime
    existing_runtime = runtime
    return runtime
