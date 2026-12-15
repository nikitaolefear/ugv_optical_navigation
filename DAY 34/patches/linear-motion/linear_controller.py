"""Bidirectional linear motion along a single route axis.

Uses an along-track coordinate `s` (metres from route origin). Platform yaw is
not rewritten for reverse: FORWARD/REVERSE are body-axis traction signs.

Never opens serial, Pixhawk, VESC, or ExternalNav TX. Callers must keep
hardware outputs inhibited; this module only emits a capped duty command for
simulation or a future gated actuator.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Iterable, Sequence


VESC_DUTY_LIMIT = 0.02  # absolute 2% both directions — do not raise
ARRIVAL_TOL_M = 0.05
STOP_SPEED_M_S = 0.02
DECEL_DISTANCE_M = 1.0
CRUISE_DUTY = VESC_DUTY_LIMIT


class Direction(str, Enum):
    HOLD = 'HOLD'
    FORWARD = 'FORWARD'
    REVERSE = 'REVERSE'


class Phase(str, Enum):
    IDLE = 'IDLE'
    RUNNING = 'RUNNING'
    ARRIVED = 'ARRIVED'
    HOLDING = 'HOLDING'
    STOPPED = 'STOPPED'
    FAULT = 'FAULT'


@dataclass
class PoseSample:
    """Route coordinate from optical/EKF or a mock integrator."""
    s_m: float
    yaw_rad: float = 0.0
    speed_m_s: float = 0.0
    fresh: bool = True


@dataclass
class MotionCommand:
    """Signed body-forward duty in [-VESC_DUTY_LIMIT, +VESC_DUTY_LIMIT]."""
    duty: float
    direction: Direction
    remaining_m: float
    target_s_m: float | None
    waypoint_index: int
    waypoints: list[float]
    phase: Phase
    progress_pct: float
    goal_reached: bool
    cyclic: bool
    real_hardware: bool = False
    note: str = 'SIMULATION_ONLY'


@dataclass
class LinearMotionController:
    """Autonomous 1-D controller: FORWARD and REVERSE without yaw flip."""

    arrival_tol_m: float = ARRIVAL_TOL_M
    decel_distance_m: float = DECEL_DISTANCE_M
    cruise_duty: float = CRUISE_DUTY
    duty_limit: float = VESC_DUTY_LIMIT
    waypoints: list[float] = field(default_factory=list)
    cyclic: bool = False
    index: int = 0
    phase: Phase = Phase.IDLE
    direction: Direction = Direction.HOLD
    stop_latched: bool = False
    _last_s: float | None = None
    minimum_command: float = 0.0

    def __post_init__(self) -> None:
        if (not math.isfinite(self.minimum_command)
                or not 0 <= self.minimum_command <= min(self.cruise_duty, self.duty_limit)):
            raise ValueError('Minimum command must be between zero and cruise/limit')

    def set_waypoints(self, points: Sequence[float], *, cyclic: bool = False) -> None:
        if len(points) < 1:
            raise ValueError('Need at least one target coordinate')
        cleaned = [float(p) for p in points]
        if any(not math.isfinite(v) for v in cleaned):
            raise ValueError('Waypoint must be finite')
        self.waypoints = cleaned
        self.cyclic = bool(cyclic)
        self.index = 0
        self.phase = Phase.IDLE
        self.direction = Direction.HOLD
        self.stop_latched = False

    def clear(self) -> None:
        self.waypoints = []
        self.index = 0
        self.phase = Phase.IDLE
        self.direction = Direction.HOLD
        self.stop_latched = False

    def start(self) -> None:
        if self.stop_latched:
            raise RuntimeError('STOP latched; RESET required')
        if not self.waypoints:
            raise RuntimeError('No waypoints configured')
        self.phase = Phase.RUNNING
        self.direction = Direction.HOLD

    def stop(self) -> None:
        self.stop_latched = True
        self.phase = Phase.STOPPED
        self.direction = Direction.HOLD

    def reset(self) -> None:
        self.stop_latched = False
        self.index = 0
        self.phase = Phase.IDLE
        self.direction = Direction.HOLD

    @staticmethod
    def heading_sign(yaw_rad: float) -> float:
        """+1 if body forward aligns with +s, -1 if opposite (≈±π)."""
        # Project body +X onto route +s using cos(yaw).
        c = math.cos(yaw_rad)
        if abs(c) < 1e-6:
            # Degenerate sideways pose: treat as +s for fail-closed HOLD later.
            return 0.0
        return 1.0 if c >= 0.0 else -1.0

    def choose_direction(self, pose: PoseSample, target_s: float) -> Direction:
        delta = target_s - pose.s_m
        if abs(delta) <= self.arrival_tol_m:
            return Direction.HOLD
        sign = self.heading_sign(pose.yaw_rad)
        if sign == 0.0:
            return Direction.HOLD
        # Body-forward traction increases s when sign>0; decreases s when sign<0.
        # Need delta_s * sign > 0 ⇒ FORWARD, else REVERSE — without changing yaw.
        return Direction.FORWARD if delta * sign > 0 else Direction.REVERSE

    def _duty_for(self, direction: Direction, remaining: float) -> float:
        if direction is Direction.HOLD:
            return 0.0
        mag = self.cruise_duty
        if remaining < self.decel_distance_m:
            mag = self.cruise_duty * max(remaining / self.decel_distance_m, 0.05)
        mag = min(max(mag, self.minimum_command), self.duty_limit)
        signed = mag if direction is Direction.FORWARD else -mag
        return max(-self.duty_limit, min(self.duty_limit, signed))

    def _progress(self, pose: PoseSample) -> float:
        if not self.waypoints:
            return 0.0
        total = max(len(self.waypoints), 1)
        done = self.index
        if self.phase in (Phase.ARRIVED, Phase.HOLDING) and not self.cyclic:
            return 100.0
        target = self.waypoints[min(self.index, len(self.waypoints) - 1)]
        span = abs(target - (self._last_s if self._last_s is not None else pose.s_m))
        # Rough segment progress by remaining distance on current leg.
        rem = abs(target - pose.s_m)
        seg = 0.0 if span < 1e-9 else max(0.0, min(1.0, 1.0 - rem / max(span, rem, 1e-9)))
        return round(100.0 * (done + seg) / total, 2)

    def tick(self, pose: PoseSample) -> MotionCommand:
        if not pose.fresh or not all(math.isfinite(v) for v in (pose.s_m, pose.speed_m_s)):
            self.phase = Phase.FAULT
            self.direction = Direction.HOLD
            return self._command(0.0, None, pose, goal=False, note='POSE_STALE')

        if self.stop_latched or self.phase is Phase.STOPPED:
            self.direction = Direction.HOLD
            return self._command(0.0, None, pose, goal=False, note='STOP_LATCH')

        if self.phase in (Phase.IDLE, Phase.FAULT) or not self.waypoints:
            self.direction = Direction.HOLD
            return self._command(0.0, None, pose, goal=False)

        if self.index >= len(self.waypoints):
            if self.cyclic and self.waypoints:
                self.index = 0
            else:
                self.phase = Phase.HOLDING
                self.direction = Direction.HOLD
                return self._command(0.0, self.waypoints[-1], pose, goal=True)

        target = self.waypoints[self.index]
        remaining = abs(target - pose.s_m)
        arrived = remaining <= self.arrival_tol_m and abs(pose.speed_m_s) <= STOP_SPEED_M_S

        if arrived:
            self.index += 1
            if self.index >= len(self.waypoints):
                if self.cyclic:
                    self.index = 0
                    self.phase = Phase.RUNNING
                    # Already stopped on arrival; next tick (or same) may depart.
                    target = self.waypoints[0]
                    self.direction = Direction.HOLD
                    return self._command(0.0, target, pose, goal=True,
                                         note='LEG_COMPLETE_CYCLIC')
                self.phase = Phase.HOLDING
                self.direction = Direction.HOLD
                return self._command(0.0, target, pose, goal=True, note='MISSION_COMPLETE')
            # Arrived while stopped → immediately select next leg direction.
            self.phase = Phase.RUNNING
            target = self.waypoints[self.index]
            remaining = abs(target - pose.s_m)
            desired = self.choose_direction(pose, target)
            self.direction = desired
            duty = self._duty_for(desired, remaining)
            self._last_s = pose.s_m
            return self._command(duty, target, pose, goal=False, note='LEG_ADVANCE')

        desired = self.choose_direction(pose, target)
        # Direction change only when fully stopped.
        if (self.direction not in (Direction.HOLD, desired)
                and abs(pose.speed_m_s) > STOP_SPEED_M_S):
            # Retain the last direction until a fresh sample confirms the stop.
            duty = 0.0
            note = 'WAIT_STOP_BEFORE_REVERSAL'
        else:
            if abs(pose.speed_m_s) <= STOP_SPEED_M_S or self.direction is Direction.HOLD:
                self.direction = desired
            duty = self._duty_for(self.direction, remaining)
            note = 'TRACKING'
        self.phase = Phase.RUNNING
        self._last_s = pose.s_m
        return self._command(duty, target, pose, goal=False, note=note)

    def _command(self, duty: float, target: float | None, pose: PoseSample, *,
                 goal: bool, note: str = '') -> MotionCommand:
        rem = 0.0 if target is None else abs(target - pose.s_m)
        return MotionCommand(
            duty=max(-self.duty_limit, min(self.duty_limit, duty)),
            direction=self.direction,
            remaining_m=round(rem, 4),
            target_s_m=target,
            waypoint_index=self.index,
            waypoints=list(self.waypoints),
            phase=self.phase,
            progress_pct=self._progress(pose),
            goal_reached=goal,
            cyclic=self.cyclic,
            real_hardware=False,
            note=note or self.phase.value,
        )


def parse_waypoint_text(text: str) -> list[float]:
    """Parse '0,8,3,10,0' or '0 → 8 → 3' into floats."""
    cleaned = text.replace('→', ',').replace('->', ',').replace(';', ',')
    parts = [p.strip() for p in cleaned.replace('\n', ',').split(',') if p.strip()]
    if not parts:
        raise ValueError('Empty waypoint list')
    return [float(p) for p in parts]


def sequence_examples() -> dict[str, list[float]]:
    return {
        'rail_mixed': [0.0, 8.0, 3.0, 10.0, 0.0],
        'cyclic_ab': [0.0, 10.0],
    }
