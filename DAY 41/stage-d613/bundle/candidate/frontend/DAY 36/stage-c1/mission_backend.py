"""Stage C1 mission backend, Stage C2 optical samples, and Stage C3 safety gates.

Uses the existing LinearMotionController, along_of, pose_transform_2d, and
estimate_planar_twist. Does not open MAVLink, serial, VESC, brakes, or the
optical camera. Inactive until an explicit isolated-test activation. A zero
sink duty is not a physical stop and not a brake APPLY.
"""
from __future__ import annotations

import math
import sys
import uuid
from enum import Enum
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_STAGE_B = _ROOT / 'DAY 35' / 'stage-b-final-package' / 'ugv-stage-b-final-source-9f84da1'
sys.path.insert(0, str(_ROOT / 'DAY 34' / 'patches' / 'linear-motion'))
sys.path.insert(0, str(_ROOT / 'DAY 34' / 'prep'))
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-c2'))
sys.path.insert(0, str(_ROOT))
sys.path.insert(0, str(_STAGE_B / 'DAY 32' / 'patches' / 'fc-reboot-safety'))
sys.path.insert(0, str(_STAGE_B / 'DAY 31' / 'patches' / 'web-manual-service' / 'payload' / 'production_stop'))

from along_track import along_of, axis_from_endpoints, yaw_rad_from_deg  # noqa: E402
from control_authority import auto_failsafe_causes, source_loss_effect  # noqa: E402
from fc_boot_guard import BootGuard  # noqa: E402
from linear_controller import (  # noqa: E402
    STOP_SPEED_M_S,
    Direction,
    LinearMotionController,
    Phase,
    PoseSample,
    VESC_DUTY_LIMIT,
)
from odometry_twist import GyroSample, OpticalPose, estimate_planar_twist  # noqa: E402
from pose_transform_2d import camera_to_rover_pose  # noqa: E402

FRAME = 'HOME_FRONT_DATUM'
HOME = {'x': 0.0, 'y': 0.0}
TARGET = {'x': 2.0, 'y': 0.0}
ROUTE_POINTS = ((0.0, 0.0), (2.0, 0.0), (0.0, 0.0))
ADMISSION = 'ISOLATED_TEST'
YAW_LIMIT_RAD = math.radians(20.0)
# Optical card max_gap_s. Also the age bound estimate_planar_twist already requires.
MAX_POSE_AGE_S = 0.2
# Same published freshness bound. The twist function has no separate gyro-skew constant.
MAX_GYRO_SKEW_S = MAX_POSE_AGE_S
# Optical card same_frame_jump_m.
JUMP_M = 0.10
# check_hold_only heartbeat freshness. Not a motion permission.
HEARTBEAT_MAX_S = 1.5
# ControlSession lease. An older IPC ACK does not restore permission.
ACK_LEASE_S = 0.35
# Bumper contact recorded by OwnerProductionStop as FRONT_PRESSED.
BUMPER_CONTACT = 'PRESSED'
MARKERS = (23, 24, 25)
# Passed to the controller only so a missing speed cannot satisfy STOP_SPEED.
_NOT_STOPPED = STOP_SPEED_M_S + 1.0
_DUPLICATE = object()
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


class MockBrakeSink:
    """APPLY request log. A request is not physical APPLY, ACK, or PWM."""

    def __init__(self) -> None:
        self.requests: list[str] = []

    def apply(self) -> str:
        self.requests.append('APPLY')
        return 'REQUESTED'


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
        self.brakes = MockBrakeSink()
        self.enabled = False
        self._boot = BootGuard()
        self._clear_safety()
        self.state = MissionState.INACTIVE
        self.mission_id: str | None = None
        self.reason = ''
        self.reached: list[float] = []
        self.controller = LinearMotionController()
        self.last_note = ''
        self.along_m = None
        self.speed_state = 'UNKNOWN'
        self.stop_confirmed = False
        self._previous = None
        self._last_acquired = None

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
        self.along_m = None
        self.speed_state = 'UNKNOWN'
        self.stop_confirmed = False
        self._previous = None
        self._last_acquired = None
        self._boot = BootGuard()
        self._clear_safety()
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
        self.admission_valid = True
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
        fault = self._safety_fault(pose)
        if fault is not None:
            state, reason, channel_down = fault
            self._end(state, reason, channel_down=channel_down)
            return self.status()
        if isinstance(pose, dict) and 'optical_measurement' in pose:
            sample = self._optical_sample(pose)
            if sample is _DUPLICATE:
                self.speed_state = 'UNKNOWN'
                self.stop_confirmed = False
                self.last_note = 'DUPLICATE_POSE'
                return self.status()
        else:
            sample = self._sample(pose)
        if sample is None:
            self._end(MissionState.FAULT, 'INVALID_POSE')
            return self.status()
        if isinstance(pose, dict) and pose.get('velocity') == 'UNAVAILABLE':
            self.speed_state = 'UNKNOWN'
            self.stop_confirmed = False
            self._end(MissionState.FAULT, 'UNKNOWN_SPEED')
            return self.status()
        apply_already = self._apply_requested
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
        if command.direction is Direction.REVERSE or command.duty < 0:
            self._block_reverse(command)
            return self.status()
        if command.note == 'WAIT_STOP_BEFORE_REVERSAL':
            self._stop_requested = True
        if command.note == 'MISSION_COMPLETE' or self._home_pending:
            self._home_gate(pose, command, apply_already)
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
            'along_m': self.along_m,
            'speed_state': self.speed_state,
            'stop_confirmed': self.stop_confirmed,
            'reverse_admitted': self.reverse_admitted,
            'brake_request': self.brake_request,
            'brake_state': self.brake_state,
            'command_delivery': self.command_delivery,
            'physical_stop': 'UNKNOWN',
            'admission_valid': self.admission_valid,
            'ack_accepted': self.ack_accepted,
            'auto_resume': False,
        }

    def _clear_safety(self) -> None:
        self.admission_valid = False
        self.reverse_admitted = False
        self.brake_request = None
        self.brake_state = 'UNKNOWN'
        self.command_delivery = 'MOCK'
        self.ack_accepted = False
        self._apply_requested = False
        self._home_pending = False
        self._stop_requested = False
        self._movement_was_allowed = False
        self.arm_calls = 0
        self.release_calls = 0
        self.reset_calls = 0

    def _block_reverse(self, command) -> None:
        # RELEASE, STOP RESET and ARM are not accepted in this stage.
        self.reverse_admitted = False
        self.reason = 'REVERSE_BLOCKED_PENDING_ACCEPTANCE'
        self.last_note = 'REVERSE_BLOCKED'
        if command.note == 'LEG_ADVANCE':
            self.reached.append(self.controller.waypoints[self.controller.index - 1])
        self.sink.zero()

    def _home_gate(self, pose, command, apply_already: bool) -> None:
        self._home_pending = True
        self.sink.zero()
        if not apply_already:
            self._request_apply(delivered=True)
            self.stop_confirmed = False
            self.last_note = 'HOME_APPLY_REQUESTED'
            self.reason = 'WAIT_BRAKE_CONFIRMATION'
            return
        physical = _brake_physical(pose)
        if physical == 'UNAVAILABLE':
            self._end(MissionState.FAULT, 'BRAKE_UNCONFIRMED', channel_down=True)
            return
        self.brake_state = 'APPLIED' if physical == 'APPLIED' else 'UNKNOWN'
        if physical != 'APPLIED':
            self.last_note = 'BRAKE_UNCONFIRMED'
            self.reason = 'WAIT_BRAKE_CONFIRMATION'
            return
        if not (self._stop_requested and self.stop_confirmed and self.admission_valid):
            self.stop_confirmed = False
            self.reason = 'WAIT_STOP_CONFIRMATION'
            return
        self.reached.append(self.controller.waypoints[-1])
        if self.reached == [0.0, 2.0, 0.0]:
            self.state = MissionState.COMPLETED
            self.reason = 'MISSION_COMPLETE'
            self.last_note = 'MISSION_COMPLETE'
        else:
            self._end(MissionState.FAULT, 'ROUTE_INCOMPLETE')

    def _request_apply(self, *, delivered: bool) -> None:
        self.brakes.apply()
        self.brake_request = 'APPLY'
        self._apply_requested = True
        self.brake_state = 'UNKNOWN'
        self.command_delivery = 'MOCK' if delivered else 'UNKNOWN'

    def _safety_fault(self, pose):
        if self._stop_latched() or (isinstance(pose, dict) and pose.get('stop') is True):
            return MissionState.ABORTED, 'STOP', False
        if self._inhibit_blocked(pose):
            return MissionState.ABORTED, 'INHIBIT', False
        if isinstance(pose, dict) and (pose.get('bumper') == BUMPER_CONTACT or pose.get('contact') == BUMPER_CONTACT):
            return MissionState.ABORTED, 'BUMPER', False
        if isinstance(pose, dict) and pose.get('owner_link') == 'LOST':
            if 'OWNER_LOST' in auto_failsafe_causes():
                return MissionState.FAULT, 'OWNER_LOST', True
        if isinstance(pose, dict) and pose.get('ipc') == 'ERROR':
            return MissionState.FAULT, 'IPC_FAULT', True
        if isinstance(pose, dict) and pose.get('wifi_up') is False:
            if source_loss_effect('AUTO') == 'SAFE_STOP':
                return MissionState.FAULT, 'WIFI_LOST', True
        if isinstance(pose, dict) and (
            pose.get('movement_permission') == 'REVOKED'
            or (self._movement_was_allowed and not self._movement_allowed())
        ):
            return MissionState.ABORTED, 'MOVEMENT_REVOKED', False
        if self._movement_allowed():
            self._movement_was_allowed = True
        if isinstance(pose, dict):
            self._note_ack(pose.get('ipc_ack_age_s'))
            heartbeat = _heartbeat_lost(pose.get('fc'))
            if heartbeat:
                return MissionState.FAULT, 'HEARTBEAT_LOST', True
            boot = pose.get('time_boot_ms')
            fc = pose.get('fc')
            if boot is None and isinstance(fc, dict):
                boot = fc.get('time_boot_ms')
            if boot is not None and self._boot.observe(boot)['reboot']:
                return MissionState.ABORTED, 'FC_REBOOT', True
        return None

    def _note_ack(self, age) -> None:
        self.ack_accepted = False
        if age is None:
            return
        try:
            age = float(age)
        except (TypeError, ValueError):
            self.ack_accepted = False
            return
        if math.isfinite(age) and 0.0 <= age <= ACK_LEASE_S:
            self.ack_accepted = True

    def _inhibit_blocked(self, pose) -> bool:
        if isinstance(pose, dict) and pose.get('inhibit') is True:
            return True
        owner = self.owner
        if owner is None:
            return False
        try:
            blocked = getattr(owner, 'inhibit_blocked', None)
            if callable(blocked):
                return bool(blocked())
            if hasattr(owner, 'snapshot'):
                return bool(getattr(owner.snapshot(), 'inhibit_blocked', False))
        except (AttributeError, TypeError):
            return True
        return False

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
        supplied = 'speed_m_s' in pose
        try:
            x, y, yaw = float(x), float(y), float(yaw)
            speed = float(pose['speed_m_s']) if supplied else _NOT_STOPPED
        except (TypeError, ValueError):
            return None
        if not all(math.isfinite(v) for v in (x, y, yaw, speed)):
            return None
        yaw_rad = yaw_rad_from_deg(yaw)
        if abs(yaw_rad) > YAW_LIMIT_RAD:
            return None
        self.along_m = along_of({'x': x, 'y': y}, HOME, _AXIS)
        if supplied:
            self.speed_state = speed
            self.stop_confirmed = abs(speed) <= STOP_SPEED_M_S
        else:
            self.speed_state = 'UNKNOWN'
            self.stop_confirmed = False
        return PoseSample(
            s_m=self.along_m,
            yaw_rad=yaw_rad,
            speed_m_s=speed,
            fresh=True,
        )

    def _optical_sample(self, pose: dict):
        measurement = pose.get('optical_measurement')
        if not isinstance(measurement, dict):
            return None
        if pose.get('pose_fresh') is not True or pose.get('reason') != 'VALID_POSE':
            return None
        if measurement.get('fresh') is not True:
            return None
        try:
            acquired = float(measurement['acquired_at'])
            age = float(measurement['age_s'])
            now = float(pose['now'])
            marker = int(measurement['source_marker'])
        except (KeyError, TypeError, ValueError):
            return None
        if not all(math.isfinite(v) for v in (acquired, age, now)):
            return None
        if 'marker' in pose and pose.get('marker') != marker:
            return None
        if marker not in MARKERS:
            return None
        if 'pose_age_s' in pose:
            try:
                poll_age = float(pose['pose_age_s'])
            except (TypeError, ValueError):
                return None
            if not math.isfinite(poll_age) or poll_age > MAX_POSE_AGE_S:
                return None
        if age > MAX_POSE_AGE_S or now < acquired or now - acquired > MAX_POSE_AGE_S:
            return None
        if self._last_acquired is not None and acquired == self._last_acquired:
            return _DUPLICATE
        rover = _rover_pose(pose)
        if rover is None:
            return None
        x, y, yaw_deg = rover
        yaw_rad = yaw_rad_from_deg(yaw_deg)
        if abs(yaw_rad) > YAW_LIMIT_RAD:
            return None
        current = OpticalPose(acquired, marker, x, y, yaw_rad)
        if self._previous is not None:
            jump = math.hypot(current.x_m - self._previous.x_m, current.y_m - self._previous.y_m)
            if not math.isfinite(jump) or jump > JUMP_M:
                return None
        previous = self._previous if self._previous is not None and self._previous.marker == marker else None
        gyro = _gyro(pose.get('gyro'), now)
        twist = estimate_planar_twist(
            previous, current, gyro, now=now,
            max_pose_age_s=MAX_POSE_AGE_S, max_gyro_skew_s=MAX_GYRO_SKEW_S,
        )
        self._previous = current
        self._last_acquired = acquired
        self.along_m = along_of({'x': x, 'y': y}, HOME, _AXIS)
        # A twist the FC has not confirmed is not a speed the stop gate may use.
        if twist is None or not _fc_confirmed(pose.get('fc')):
            self.speed_state = 'UNKNOWN'
            self.stop_confirmed = False
            controller_speed = _NOT_STOPPED
        else:
            measured = math.hypot(twist.forward_m_s, twist.right_m_s)
            self.speed_state = measured
            self.stop_confirmed = measured <= STOP_SPEED_M_S
            controller_speed = measured
        return PoseSample(self.along_m, yaw_rad, controller_speed, True)

    def _end(self, state: MissionState, reason: str, *, channel_down: bool = False) -> None:
        if self.state is MissionState.RUNNING:
            self.controller.stop()
        if self.state in (MissionState.PREPARED, MissionState.ADMITTED, MissionState.RUNNING):
            self.state = state
            self.reason = reason
        self._previous = None
        self._last_acquired = None
        self.speed_state = 'UNKNOWN'
        self.stop_confirmed = False
        self.reverse_admitted = False
        self._home_pending = False
        self.admission_valid = False
        self.sink.zero()
        if not self._apply_requested:
            self._request_apply(delivered=not channel_down)
        if channel_down:
            self.command_delivery = 'UNKNOWN'
            self.brake_state = 'UNKNOWN'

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


def _rover_pose(pose: dict):
    if all(key in pose for key in ('camera_x', 'camera_y', 'camera_yaw')):
        try:
            return camera_to_rover_pose(
                float(pose['camera_x']), float(pose['camera_y']), float(pose['camera_yaw']),
            )
        except (TypeError, ValueError):
            return None
    try:
        x = pose['rover_world_x'] if 'rover_world_x' in pose else pose['x']
        y = pose['rover_world_y'] if 'rover_world_y' in pose else pose['y']
        yaw = pose['rover_yaw'] if 'rover_yaw' in pose else pose['yaw_deg']
        x, y, yaw = float(x), float(y), float(yaw)
    except (KeyError, TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in (x, y, yaw)):
        return None
    return x, y, yaw


def _gyro(raw, now: float):
    if not isinstance(raw, dict):
        return None
    try:
        gyro = GyroSample(
            float(raw['measured_at']), float(raw['roll_rad_s']),
            float(raw['pitch_rad_s']), float(raw['yaw_rad_s']),
        )
    except (KeyError, TypeError, ValueError):
        return None
    if gyro.measured_at > now:
        return None
    return gyro


def _brake_physical(pose) -> str:
    if not isinstance(pose, dict):
        return 'UNKNOWN'
    if pose.get('brake_channel') == 'UNAVAILABLE':
        return 'UNAVAILABLE'
    if pose.get('brake_physical') == 'APPLIED':
        return 'APPLIED'
    return 'UNKNOWN'


def _heartbeat_lost(fc) -> bool:
    if not isinstance(fc, dict):
        return False
    if fc.get('heartbeat_fresh') is False:
        return True
    if 'heartbeat_age_s' not in fc:
        return False
    try:
        age = float(fc['heartbeat_age_s'])
    except (TypeError, ValueError):
        return True
    return not math.isfinite(age) or age > HEARTBEAT_MAX_S


def _fc_confirmed(fc) -> bool:
    if not isinstance(fc, dict) or fc.get('disarmed') is not True:
        return False
    try:
        age = float(fc['heartbeat_age_s'])
    except (KeyError, TypeError, ValueError):
        return False
    return math.isfinite(age) and 0.0 <= age <= HEARTBEAT_MAX_S


def home_target_route() -> dict:
    return {
        'frame': FRAME,
        'points': [{'x': x, 'y': y} for x, y in ROUTE_POINTS],
    }
