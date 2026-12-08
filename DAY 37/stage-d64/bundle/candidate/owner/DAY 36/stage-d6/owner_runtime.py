"""One mission cycle on the Owner the process already has.

The Owner, telemetry cache, and optical pipeline are the caller's objects.
This module does not construct a reader, open a socket, or start a second
backend. Closing the runtime revokes the admission and does not resume it.
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-d3'))

from owner_mission import OwnerMission  # noqa: E402


class OwnerRuntime:
    def __init__(self, owner, telemetry, optical, diagnostics=None, clock=None):
        self.owner = owner
        self.telemetry = telemetry
        self.optical = optical
        self.diagnostics = diagnostics
        self.clock = clock
        self.mission = OwnerMission(owner, telemetry, optical, diagnostics)
        self.desk = None
        self.closed = False
        self.generation = 0
        self.cycles = 0

    def attach(self, desk):
        if self.desk is not None:
            raise RuntimeError('Owner runtime already has an HMI desk')
        self.desk = desk

    def cycle(self, now):
        if self.closed:
            raise RuntimeError('Owner runtime is closed')
        self.cycles += 1
        return self.mission.cycle(now)

    def lose_ipc(self):
        """Owner, IPC, or FC link lost. The old admission cannot be resumed."""
        self.generation += 1
        if hasattr(self.telemetry, 'state'):
            self.telemetry.state = 'LOST'
        desk = self.desk
        if desk is not None:
            desk.revoke()
            desk.set_link(False)

    def reconnect(self):
        if hasattr(self.telemetry, 'state'):
            self.telemetry.state = 'READING'
        if self.desk is not None:
            self.desk.set_link(True)

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.generation += 1
        self.mission.stop()
        if self.desk is not None:
            self.desk.revoke()


def build_owner_runtime(owner, telemetry, optical, diagnostics=None, clock=None):
    """The Owner process calls this once. A second call on the same Owner fails."""
    return OwnerRuntime(owner, telemetry, optical, diagnostics, clock)
