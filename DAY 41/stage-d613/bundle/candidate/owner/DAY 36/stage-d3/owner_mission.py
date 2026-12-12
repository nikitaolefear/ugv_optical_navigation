"""One MissionBackend cycle on the existing Owner.

The Owner, its telemetry cache, and ExternalNav stay the callers' objects.
This module does not construct a reader, does not open serial, and does not
call ExternalNav.tick or PixhawkTelemetry.start. MockMotionSink and
MockBrakeSink are the only outputs. A configuration flag cannot turn a
physical output on.

The optical sample is the Owner snapshot plus route_pose. FRD x/y/q published
by the optical worker is turned back into HOME_FRONT_DATUM with the inverse
of owner_optical_worker.flu_to_local_frd. Camera x/y/yaw still goes through
camera_to_rover_pose. No new datum and no new motion controller.

Production velocity stays UNCONFIRMED. Brake PWM, ACK, dispatch, and a single
operator note stay out of the physical brake state.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-d1'))
sys.path.insert(0, str(_ROOT))

from mission_backend import (  # noqa: E402
    ADMISSION,
    JUMP_M,
    MAX_GYRO_SKEW_S,
    MAX_POSE_AGE_S,
    MissionBackend,
    MissionRejected,
    MockBrakeSink,
    MockMotionSink,
    home_target_route,
)
from pose_transform_2d import camera_to_rover_pose  # noqa: E402
from velocity_stationary import (  # noqa: E402
    StationaryResult,
    StationaryWindow,
    VelocityTracker,
    optical_sample,
)

ADDITIONAL_HARDWARE = ()
FRAME = 'HOME_FRONT_DATUM'
# Future physical check only. It does not replace HOME → TARGET → HOME.
FORWARD_ACCEPTANCE = {
    'stage': 'FUTURE_PHYSICAL_ACCEPTANCE',
    'route': 'HOME → TARGET 2 м',
    'frame': FRAME,
    'body_turn': False,
    'auto_return': False,
    'replaces_primary_mission': False,
}


def owner_flu_pose(route):
    """HOME_FRONT_DATUM pose from the Owner's already published route pose."""
    if not isinstance(route, dict):
        return None
    try:
        if all(key in route for key in ('camera_x', 'camera_y', 'camera_yaw')):
            return camera_to_rover_pose(
                float(route['camera_x']), float(route['camera_y']), float(route['camera_yaw']),
            )
        if route.get('frame') == FRAME and all(key in route for key in ('x', 'y', 'yaw_deg')):
            return float(route['x']), float(route['y']), float(route['yaw_deg'])
        if all(key in route for key in ('x', 'y', 'q')):
            quat = route['q']
            if not isinstance(quat, (list, tuple)) or len(quat) != 4:
                return None
            yaw_frd = math.degrees(2.0 * math.atan2(float(quat[3]), float(quat[0])))
            # Inverse of owner_optical_worker.flu_to_local_frd.
            return float(route['x']), -float(route['y']), _wrap_deg(-yaw_frd)
    except (TypeError, ValueError):
        return None
    return None


class OwnerMission:
    def __init__(self, owner, telemetry, optical, diagnostics=None):
        if owner is None or telemetry is None or optical is None:
            raise MissionRejected('Existing Owner, telemetry cache, and optical pose are required')
        if getattr(owner, 'mission_cycle', None) is not None:
            raise MissionRejected('Owner already has a mission cycle')
        if getattr(owner, 'mission_backend', None) is not None:
            raise MissionRejected('Owner already has a mission backend')
        self.owner = owner
        self.telemetry = telemetry
        self.optical = optical
        self.diagnostics = diagnostics
        self.backend = MissionBackend()
        self.backend.attach_owner(owner)
        owner.mission_cycle = self
        self.velocity = VelocityTracker(
            max_pose_age_s=MAX_POSE_AGE_S,
            max_skew_s=MAX_GYRO_SKEW_S,
            max_jump_m=JUMP_M,
        )
        self._window = None
        self._stop_noted = False
        self._hardware_request = False
        self._operator_note = None
        self._link_seen = False
        self._link_up = False

    @property
    def real_output_enabled(self):
        return False

    def configure(self, **flags):
        if flags.get('clear_stop') or flags.get('stop_latch') is False:
            raise MissionRejected('STOP latch cannot be cleared from mission config')
        if any(flags.get(name) for name in (
            'real_output', 'arm', 'release', 'reset', 'set_mode', 'tx', 'motion',
        )):
            self._hardware_request = True
        return self.output_status()

    def arm(self, *_args, **_kwargs):
        raise MissionRejected('ARM blocked')

    def release(self, *_args, **_kwargs):
        raise MissionRejected('RELEASE blocked')

    def reset(self, *_args, **_kwargs):
        raise MissionRejected('STOP RESET blocked')

    def set_mode(self, *_args, **_kwargs):
        raise MissionRejected('SET_MODE blocked')

    def enable_tx(self, *_args, **_kwargs):
        raise MissionRejected('ExternalNav TX blocked')

    def prepare(self):
        self._assert_mock()
        if self._hardware_request:
            raise MissionRejected('Physical mission blocked')
        self.backend.activate_isolated_test()
        return self.backend.prepare(home_target_route())

    def start(self):
        self._assert_mock()
        if self._hardware_request:
            raise MissionRejected('Physical mission blocked')
        self.backend.admit(ADMISSION)
        self.backend.start()

    def stop(self):
        if hasattr(self.owner, 'stop_latch'):
            self.owner.stop_latch = True
        self.backend.stop()

    def note_operator_observation(self, note):
        """Record a human note. It is not brake feedback and is not stored as such."""
        self._operator_note = note
        return self.brake_report(self._stationary_result())

    def set_stationary_bounds(self, **bounds):
        """Optional offline window. It does not accept the brakes or the mission."""
        self._window = StationaryWindow(**bounds)

    def cycle(self, now):
        self._assert_mock()
        now = float(now)
        lost = self._note_link()
        sample, optical = self._mission_sample(now)
        if lost or self._inhibit():
            sample['inhibit'] = self._inhibit()
        if lost:
            sample['owner_link'] = 'LOST'
        if _latched(self.owner):
            sample['stop'] = True
        assessment = None
        if optical is not None:
            assessment = self.velocity.assess(optical, self.telemetry, now=now)
            boot_ms = None if assessment is None else assessment.time_boot_ms
            if type(boot_ms) in (int, float) and assessment.reason != 'FOREIGN_SOURCE':
                sample['time_boot_ms'] = boot_ms
            if assessment.state == 'VALID':
                sample['gyro'] = {
                    'measured_at': assessment.attitude_received_at,
                    'roll_rad_s': assessment.roll_rad_s,
                    'pitch_rad_s': assessment.pitch_rad_s,
                    'yaw_rad_s': assessment.yaw_rad_s,
                }
        stationary = self._observe_stationary(optical)
        mission = self.backend.tick(sample)
        return {
            'mission': mission,
            'velocity_state': None if assessment is None else assessment.state,
            'velocity_reason': None if assessment is None else assessment.reason,
            'forward_m_s': None if assessment is None else assessment.forward_m_s,
            'right_m_s': None if assessment is None else assessment.right_m_s,
            'production_velocity': 'UNCONFIRMED',
            'stationary': stationary.state,
            'stationary_reason': stationary.reason,
            'brake': self.brake_report(stationary),
            'real_output_enabled': False,
            'acceptance': dict(FORWARD_ACCEPTANCE),
            'auto_resume': False,
        }

    def output_status(self):
        return {
            'real_output_enabled': False,
            'sink': type(self.backend.sink).__name__,
            'brakes': type(self.backend.brakes).__name__,
            'additional_hardware': ADDITIONAL_HARDWARE,
            'acceptance': dict(FORWARD_ACCEPTANCE),
        }

    def brake_report(self, stationary):
        return {
            'command_requested': self.backend.brake_request,
            'command_dispatched': self.backend.command_delivery,
            'pwm_reported': self._pwm(),
            'optical_stationary': None if stationary is None else stationary.state,
            'operator_observation': self._operator_note,
            'operator_observation_is_feedback': False,
            'physical': 'UNKNOWN',
        }

    def _mission_sample(self, now):
        snapshot = self.optical.snapshot()
        if not isinstance(snapshot, dict):
            snapshot = {}
        blocked = snapshot.get('tx_enabled') is True or snapshot.get('sent') not in (0, None)
        measurement = snapshot.get('optical_measurement')
        route = self.optical.route_pose() if snapshot.get('pose_fresh') is True and not blocked else None
        sample = {
            'now': now,
            'pose_fresh': False,
            'pose_age_s': snapshot.get('pose_age_s', MAX_POSE_AGE_S + 1),
            'reason': 'TX_BLOCKED' if blocked else (snapshot.get('reason') or 'NO_CURRENT_VALID_POSE'),
            'fc': self._fc(now),
        }
        if not isinstance(measurement, dict) or route is None:
            return sample, None
        flu = owner_flu_pose(route)
        if flu is None:
            return sample, None
        try:
            marker = int(measurement.get('source_marker', route.get('source_marker')))
            acquired = float(measurement.get('acquired_at', route['acquired_at']))
            age = float(measurement.get('age_s', snapshot.get('pose_age_s')))
        except (KeyError, TypeError, ValueError):
            return sample, None
        fresh = measurement.get('fresh') is True and snapshot.get('pose_fresh') is True
        x_m, y_m, yaw_deg = flu
        sample.update(
            pose_fresh=fresh,
            pose_age_s=age,
            reason=snapshot.get('reason') or 'NO_CURRENT_VALID_POSE',
            marker=marker,
            rover_world_x=x_m,
            rover_world_y=y_m,
            rover_yaw=yaw_deg,
            optical_measurement={
                'acquired_at': acquired,
                'age_s': age,
                'fresh': fresh,
                'source_marker': marker,
            },
        )
        try:
            optical = optical_sample(
                acquired, marker, x_m, y_m, math.radians(yaw_deg), fresh=fresh,
            )
        except (TypeError, ValueError):
            return sample, None
        return sample, optical

    def _fc(self, now):
        messages = getattr(self.telemetry, 'messages', None)
        entry = messages.get('HEARTBEAT') if isinstance(messages, dict) else None
        if not isinstance(entry, tuple) or len(entry) != 2:
            return {'heartbeat_fresh': False}
        try:
            age = now - float(entry[0])
            armed = bool(int(getattr(entry[1], 'base_mode', 0)) & 128)
        except (TypeError, ValueError):
            return {'heartbeat_fresh': False}
        return {
            'disarmed': not armed,
            'heartbeat_age_s': age,
            'heartbeat_fresh': math.isfinite(age) and 0.0 <= age <= 1.5,
        }

    def _note_link(self):
        state = getattr(self.telemetry, 'state', 'READING')
        up = state in ('READING', None)
        lost = self._link_seen and self._link_up and not up
        if self._link_seen and up != self._link_up:
            self.velocity.note_reconnect()
        self._link_seen = True
        self._link_up = up
        return lost

    def _inhibit(self):
        owner = self.owner
        flag = getattr(owner, 'inhibit_blocked', None)
        if flag is True:
            return True
        if callable(flag):
            try:
                return bool(flag())
            except (AttributeError, TypeError):
                return True
        return False

    def _observe_stationary(self, optical):
        if self._window is None:
            return self._stationary_result()
        stopped = _latched(self.owner) or self.backend.state.value in ('aborted', 'fault')
        if not stopped:
            return self._stationary_result()
        if not self._stop_noted:
            at = optical.acquired_at if optical is not None else 0.0
            self._window.note_stop(at - 1e-6)
            self._stop_noted = True
        if optical is None:
            return self._stationary_result()
        return self._window.observe(optical, session=self.velocity.session_id)

    def _stationary_result(self):
        return StationaryResult('UNKNOWN', 'PRODUCTION_WINDOW_UNSET', 'UNKNOWN', False, None, None)

    def _pwm(self):
        unknown = {'state': 'UNKNOWN', 'servo5_raw_us': None, 'servo6_raw_us': None}
        diagnostics = self.diagnostics
        if diagnostics is None or not hasattr(diagnostics, 'snapshot'):
            return unknown
        try:
            raw = diagnostics.snapshot().get('brake_pwm') or {}
        except (AttributeError, TypeError):
            return unknown
        if not isinstance(raw, dict):
            return unknown
        return {
            'state': raw.get('servo_state') or 'UNKNOWN',
            'servo5_raw_us': raw.get('servo5_raw_us'),
            'servo6_raw_us': raw.get('servo6_raw_us'),
        }

    def _assert_mock(self):
        sink, brakes = self.backend.sink, self.backend.brakes
        intact = (
            type(sink) is MockMotionSink and type(brakes) is MockBrakeSink
            and sink.write.__func__ is MockMotionSink.write
            and brakes.apply.__func__ is MockBrakeSink.apply
        )
        if not intact:
            self.backend.sink = MockMotionSink()
            self.backend.brakes = MockBrakeSink()
            raise MissionRejected('Real output blocked')


def _latched(owner):
    if owner is None:
        return True
    try:
        if hasattr(owner, 'snapshot'):
            snap = owner.snapshot()
            if hasattr(snap, 'stop_latch'):
                return bool(snap.stop_latch)
            if isinstance(snap, dict) and 'stop_latch' in snap:
                return bool(snap['stop_latch'])
        return bool(owner.stop_latch)
    except (AttributeError, TypeError):
        return True


def _wrap_deg(angle):
    return (angle + 180.0) % 360.0 - 180.0
