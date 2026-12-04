"""Fail-closed gate in front of LinearMotionController.

Reuses existing Owner/HMI lock fields. Never clears STOP, never enables TX.
Until hardware repair is confirmed, force simulation (duty for mock plant only).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'patches' / 'linear-motion'
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from linear_controller import (  # noqa: E402
    LinearMotionController,
    MotionCommand,
    Phase,
    PoseSample,
    VESC_DUTY_LIMIT,
)


@dataclass
class LockSnapshot:
    """Subset of existing Owner/HMI safety publication — names unchanged."""
    stop_latch: bool = True
    movement_allowed: bool = False
    tx_enabled: bool = False
    armed: bool = False
    release_active: bool = False
    hardware_repair_confirmed: bool = False


class GatedLinearMotion:
    def __init__(self, controller: LinearMotionController | None = None):
        self.controller = controller or LinearMotionController()

    def tick(self, pose: PoseSample, locks: LockSnapshot) -> MotionCommand:
        cmd = self.controller.tick(pose)
        blocked = (
            locks.stop_latch
            or not locks.movement_allowed
            or locks.tx_enabled
            or locks.armed
            or locks.release_active
            or not locks.hardware_repair_confirmed
        )
        if blocked:
            # Preserve planning fields; force zero duty and deny hardware.
            return MotionCommand(
                duty=0.0,
                direction=cmd.direction,
                remaining_m=cmd.remaining_m,
                target_s_m=cmd.target_s_m,
                waypoint_index=cmd.waypoint_index,
                waypoints=list(cmd.waypoints),
                phase=Phase.STOPPED if locks.stop_latch else cmd.phase,
                progress_pct=cmd.progress_pct,
                goal_reached=cmd.goal_reached,
                cyclic=cmd.cyclic,
                real_hardware=False,
                note='GATED:' + (
                    'STOP' if locks.stop_latch else
                    'NO_REPAIR_CONFIRM' if not locks.hardware_repair_confirmed else
                    'TX' if locks.tx_enabled else
                    'ARMED' if locks.armed else
                    'RELEASE' if locks.release_active else
                    'MOVEMENT_NOT_ALLOWED'
                ),
            )
        # Even after repair confirm, this prep package still refuses real TX.
        # Live traction needs a separate operator admission beyond this gate.
        return MotionCommand(
            duty=max(-VESC_DUTY_LIMIT, min(VESC_DUTY_LIMIT, cmd.duty)),
            direction=cmd.direction,
            remaining_m=cmd.remaining_m,
            target_s_m=cmd.target_s_m,
            waypoint_index=cmd.waypoint_index,
            waypoints=list(cmd.waypoints),
            phase=cmd.phase,
            progress_pct=cmd.progress_pct,
            goal_reached=cmd.goal_reached,
            cyclic=cmd.cyclic,
            real_hardware=False,
            note='SIM_ONLY:' + cmd.note,
        )
