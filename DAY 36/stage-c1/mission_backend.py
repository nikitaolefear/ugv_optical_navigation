"""Stage C1 mission backend. Isolated test sink only.

Uses the existing LinearMotionController. Does not open MAVLink, serial,
VESC, brakes, or the optical camera. Inactive until an explicit isolated-test
activation. A zero sink duty is not a physical stop and not a brake APPLY.
"""
from __future__ import annotations

import math
import sys
import uuid
from enum import Enum
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 34' / 'patches' / 'linear-motion'))
sys.path.insert(0, str(_ROOT / 'DAY 34' / 'prep'))

from along_track import along_of, axis_from_endpoints, yaw_rad_from_deg  # noqa: E402
from linear_controller import (  # noqa: E402
    LinearMotionController,
    Phase,
    PoseSample,
    VESC_DUTY_LIMIT,
)

FRAME = 'HOME_FRONT_DATUM'
HOME = {'x': 0.0, 'y': 0.0}
TARGET = {'x': 2.0, 'y': 0.0}
ROUTE_POINTS = ((0.0, 0.0), (2.0, 0.0), (0.0, 0.0))
ADMISSION = 'ISOLATED_TEST'
YAW_LIMIT_RAD = math.radians(20.0)
_AXIS = axis_from_endpoints(HOME, TARGET)


class MissionRejected(Exception):
    pass


class MissionState(str, Enum):
    INACTIVE = 'inactive'
    PREPARED = 'prepared'
    ADMITTED = 'admitted'
    RUNNING = 'running'
    COMPLETED = 'completed'
    ABORTED = 'aborted'
    FAULT = 'fault'


class MockMotionSink:
    """Duty log with no hardware ports."""

    def __init__(self) -> None:
        self.duty = 0.0
        self.writes: list[float] = []

    def write(self, duty: float) -> None:
        value = float(duty)
        if not math.isfinite(value) or abs(value) > VESC_DUTY_LIMIT + 1e-12:
            raise MissionRejected('Duty outside ±2%')
        self.duty = value
        self.writes.append(value)

    def zero(self) -> None:
        self.duty = 0.0
        self.writes.append(0.0)


class MissionBackend:
    def __init__(self, owner=None) -> None:
        if VESC_DUTY_LIMIT != 0.02:
            raise MissionRejected('VESC ±2% limit was changed')
        if _AXIS is None:
            raise MissionRejected('HOME to TARGET axis is missing')
        self.owner = owner
        self.sink = MockMotionSink()
        self.enabled = False
        self.state = MissionState.INACTIVE
        self.mission_id: str | None = None
        self.reason = ''
        self.reached: list[float] = []
        self.controller = LinearMotionController()
        self.last_note = ''

    def attach_owner(self, owner) -> None:
        if owner is None:
            raise MissionRejected('Owner is required')
        if not hasattr(owner, 'stop_latch') and not hasattr(owner, 'snapshot'):
            raise MissionRejected('Owner STOP latch is required')
        if getattr(owner, 'mission_backend', None) not in (None, self):
            raise MissionRejected('Owner already has a mission backend')
        self.owner = owner
        owner.mission_backend = self

    def activate_isolated_test(self) -> None:
        if type(self.sink) is not MockMotionSink:
            raise MissionRejected('Isolated sink required')
        self.enabled = True

    def prepare(self, route: dict) -> str:
        if not self.enabled:
            raise MissionRejected('Mission backend is inactive')
        if self.state in (MissionState.PREPARED, MissionState.ADMITTED, MissionState.RUNNING):
            raise MissionRejected('A mission is already open')
        if not _route_ok(route):
            raise MissionRejected('Route rejected')
        self.controller = LinearMotionController()
        if self.controller.duty_limit != VESC_DUTY_LIMIT:
            raise MissionRejected('Controller duty limit is not ±2%')
        self.controller.set_waypoints([0.0, 2.0, 0.0], cyclic=False)
        self.mission_id = uuid.uuid4().hex
        self.reached = []
        self.reason = ''
        self.last_note = ''
        self.state = MissionState.PREPARED
        self.sink.zero()
        return self.mission_id

    def admit(self, permit: str) -> None:
        if self.state is not MissionState.PREPARED:
            raise MissionRejected('Admit requires a prepared mission')
        if permit != ADMISSION:
            raise MissionRejected('Isolated test admission required')
        if self._stop_latched():
            raise MissionRejected('STOP latched')
        self.state = MissionState.ADMITTED

    def start(self) -> None:
        if self.state is not MissionState.ADMITTED:
            raise MissionRejected('START requires an admitted mission')
        if self._stop_latched():
            raise MissionRejected('STOP latched')
        self.controller.start()
        self.state = MissionState.RUNNING
        self.sink.zero()

    def stop(self) -> None:
        self._end(MissionState.ABORTED, 'STOP')

    def cancel(self) -> None:
        self._end(MissionState.ABORTED, 'CANCEL')

    def tick(self, pose: dict) -> dict:
        if self.state is not MissionState.RUNNING:
            self.sink.zero()
            return self.status()
        if self._stop_latched():
            self._end(MissionState.ABORTED, 'STOP')
            return self.status()
        sample = self._sample(pose)
        if sample is None:
            self._end(MissionState.FAULT, 'INVALID_POSE')
            return self.status()
        command = self.controller.tick(sample)
        self.last_note = command.note
        if command.phase is Phase.FAULT or command.note == 'POSE_STALE':
            self._end(MissionState.FAULT, 'INVALID_POSE')
            return self.status()
        if command.note == 'STOP_LATCH':
            self._end(MissionState.ABORTED, 'STOP')
            return self.status()
        if abs(command.duty) > VESC_DUTY_LIMIT + 1e-12:
            self._end(MissionState.FAULT, 'DUTY_LIMIT')
            return self.status()
        self._record(command)
        if self.state is MissionState.COMPLETED:
            self.sink.zero()
        elif self.state is MissionState.RUNNING:
            self.sink.write(command.duty)
        else:
            self.sink.zero()
        return self.status()

    def status(self) -> dict:
        return {
            'enabled': self.enabled,
            'state': self.state.value,
            'mission_id': self.mission_id,
            'reason': self.reason,
            'reached': list(self.reached),
            'sink_duty': self.sink.duty,
            'note': self.last_note,
            'movement_allowed': self._movement_allowed(),
            'real_hardware': False,
        }

    def _record(self, command) -> None:
        if command.note == 'LEG_ADVANCE':
            self.reached.append(self.controller.waypoints[self.controller.index - 1])
        elif command.note == 'MISSION_COMPLETE':
            self.reached.append(self.controller.waypoints[-1])
            if self.reached == [0.0, 2.0, 0.0]:
                self.state = MissionState.COMPLETED
                self.reason = 'MISSION_COMPLETE'
            else:
                self._end(MissionState.FAULT, 'ROUTE_INCOMPLETE')

    def _sample(self, pose: dict):
        if not isinstance(pose, dict) or pose.get('fresh') is not True:
            return None
        x = pose['x'] if 'x' in pose else pose.get('rover_world_x')
        y = pose['y'] if 'y' in pose else pose.get('rover_world_y')
        yaw = pose['yaw_deg'] if 'yaw_deg' in pose else pose.get('rover_yaw')
        speed = pose.get('speed_m_s', 0.0)
        try:
            x, y, yaw, speed = float(x), float(y), float(yaw), float(speed)
        except (TypeError, ValueError):
            return None
        if not all(math.isfinite(v) for v in (x, y, yaw, speed)):
            return None
        yaw_rad = yaw_rad_from_deg(yaw)
        if abs(yaw_rad) > YAW_LIMIT_RAD:
            return None
        return PoseSample(
            s_m=along_of({'x': x, 'y': y}, HOME, _AXIS),
            yaw_rad=yaw_rad,
            speed_m_s=speed,
            fresh=True,
        )

    def _end(self, state: MissionState, reason: str) -> None:
        if self.state is MissionState.RUNNING:
            self.controller.stop()
        if self.state in (MissionState.PREPARED, MissionState.ADMITTED, MissionState.RUNNING):
            self.state = state
            self.reason = reason
        self.sink.zero()

    def _stop_latched(self) -> bool:
        owner = self.owner
        if owner is None:
            return False
        try:
            if hasattr(owner, 'snapshot'):
                return bool(owner.snapshot().stop_latch)
            return bool(owner.stop_latch)
        except (AttributeError, TypeError):
            return True

    def _movement_allowed(self) -> bool:
        owner = self.owner
        if owner is None:
            return False
        try:
            if hasattr(owner, 'snapshot'):
                return bool(getattr(owner.snapshot(), 'movement_allowed', False))
            return bool(getattr(owner, 'movement_allowed', False))
        except (AttributeError, TypeError):
            return False


def _route_ok(route: dict) -> bool:
    if not isinstance(route, dict) or route.get('frame') != FRAME:
        return False
    points = route.get('points')
    if not isinstance(points, list) or len(points) != 3:
        return False
    try:
        seen = [(float(point['x']), float(point['y'])) for point in points]
    except (TypeError, ValueError, KeyError):
        return False
    return all(
        math.isfinite(x) and math.isfinite(y) and abs(x - ex) <= 1e-9 and abs(y - ey) <= 1e-9
        for (x, y), (ex, ey) in zip(seen, ROUTE_POINTS)
    )


def home_target_route() -> dict:
    return {
        'frame': FRAME,
        'points': [{'x': x, 'y': y} for x, y in ROUTE_POINTS],
    }
