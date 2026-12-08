"""Offline D1 velocity and D2 stationary evidence.

Reads the ATTITUDE object already stored by PixhawkTelemetry.ingest.
Does not open serial, does not construct a MAVLink reader, and does not
call PixhawkTelemetry.start. The host time on that cache entry is the
reception time, not the flight-controller sample time.

estimate_planar_twist is used unchanged. A numeric result is an offline
candidate. production velocity stays UNCONFIRMED until a physical
latency measurement fills alignment_error_s. No production threshold is
declared here: pose age, skew and jump limits are caller arguments.
The existing C2/C3 stop-speed criterion is not a stationary proof.
"""
from __future__ import annotations

import math
import sys
from dataclasses import dataclass
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_STAGE_B = _ROOT / 'DAY 35' / 'stage-b-final-package' / 'ugv-stage-b-final-source-9f84da1'
sys.path.insert(0, str(_STAGE_B / 'DAY 32' / 'patches' / 'fc-reboot-safety'))
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-c2'))
sys.path.insert(0, str(_ROOT / 'DAY 34' / 'prep'))
sys.path.insert(0, str(_ROOT))

from along_track import yaw_rad_from_deg  # noqa: E402
from fc_boot_guard import AUTOPILOT_COMPID, BootGuard  # noqa: E402
from odometry_twist import GyroSample, OpticalPose, estimate_planar_twist  # noqa: E402
from pose_transform_2d import camera_to_rover_pose  # noqa: E402

FRAME = 'HOME_FRONT_DATUM'
MARKERS = (23, 24, 25)
# DAY35 static optical evidence for a parked platform.
# It describes position noise, not velocity accuracy while moving,
# and it is not a stationary acceptance threshold.
STATIC_NOISE_X_RMS_M = 0.0015
STATIC_NOISE_Y_RMS_M = 0.0012
STATIC_NOISE_YAW_RMS_DEG = 0.032
STATIC_NOISE_XY_PEAK_TO_PEAK_M = 0.010


@dataclass(frozen=True)
class OpticalSample:
    acquired_at: float
    marker: int
    x_m: float
    y_m: float
    yaw_rad: float
    fresh: bool
    frame: str = FRAME


@dataclass(frozen=True)
class BodyRates:
    received_at: float
    time_boot_ms: int
    roll_rad_s: float
    pitch_rad_s: float
    yaw_rad_s: float
    source: tuple


@dataclass(frozen=True)
class VelocityResult:
    state: str
    reason: str
    forward_m_s: float | None
    right_m_s: float | None
    measured_at: float | None
    roll_rad_s: float | None
    pitch_rad_s: float | None
    yaw_rad_s: float | None
    time_boot_ms: int | None
    attitude_received_at: float | None
    source: tuple | None
    fc_session: tuple
    production_velocity: str
    alignment_error_s: None


@dataclass(frozen=True)
class StationaryResult:
    state: str
    reason: str
    physical_stop: str
    production_confirmed: bool
    duration_s: float | None
    span_m: float | None


def optical_sample(acquired_at, marker, x_m, y_m, yaw_rad, *, fresh=True, frame=FRAME):
    return OpticalSample(float(acquired_at), int(marker), float(x_m), float(y_m), float(yaw_rad), bool(fresh), frame)


def optical_from_camera(acquired_at, marker, camera_x, camera_y, camera_yaw, *, fresh=True):
    """HOME_FRONT_DATUM rover pose via the existing camera extrinsic."""
    x_m, y_m, yaw_deg = camera_to_rover_pose(float(camera_x), float(camera_y), float(camera_yaw))
    return optical_sample(acquired_at, marker, x_m, y_m, yaw_rad_from_deg(yaw_deg), fresh=fresh)


def read_body_rates(cache):
    """Copy ATTITUDE body rates out of an existing telemetry cache.

    The cache shape is PixhawkTelemetry.messages: kind -> (monotonic, message).
    This function never starts the reader and never opens a port.
    """
    lock = getattr(cache, 'lock', None)
    if lock is None:
        return _read_body_rates(cache)
    with lock:
        return _read_body_rates(cache)


def _read_body_rates(cache):
    messages = getattr(cache, 'messages', None)
    if not isinstance(messages, dict) or 'ATTITUDE' not in messages:
        return None, 'MISSING_GYRO'
    entry = messages['ATTITUDE']
    if not isinstance(entry, tuple) or len(entry) != 2:
        return None, 'MISSING_GYRO'
    received_at, message = entry
    if _kind(message) not in (None, 'ATTITUDE'):
        return None, 'MISSING_GYRO'
    try:
        received_at = _number(received_at)
        roll = _number(_field(message, 'rollspeed'))
        pitch = _number(_field(message, 'pitchspeed'))
        yaw = _number(_field(message, 'yawspeed'))
        source = _source(message)
        boot = _field(message, 'time_boot_ms')
    except (KeyError, AttributeError, TypeError, ValueError):
        return None, 'INVALID_BODY_RATE'
    if source[1] != AUTOPILOT_COMPID:
        return None, 'FOREIGN_SOURCE'
    cache_source = getattr(cache, 'source', None)
    if cache_source is not None and tuple(cache_source) != source:
        return None, 'FOREIGN_SOURCE'
    return BodyRates(received_at, boot, roll, pitch, yaw, source), ''


class VelocityTracker:
    """Pair fresh optical poses with one unused ATTITUDE sample.

    max_pose_age_s, max_skew_s and max_jump_m are the caller's test bounds.
    They are not calibrated production limits. alignment_error_s stays None.
    """

    def __init__(self, *, max_pose_age_s, max_skew_s, max_jump_m):
        self.max_pose_age_s = _positive(max_pose_age_s)
        self.max_skew_s = _positive(max_skew_s)
        self.max_jump_m = _positive(max_jump_m)
        self._boot = BootGuard()
        self._reconnects = 0
        self._source = None
        self._previous = None
        self._last_acquired = None
        self._last_attitude = None
        self._pending = None

    @property
    def session_id(self):
        return (self._boot.reboot_count, self._reconnects, self._source)

    def note_reconnect(self):
        """A link return is a new observation epoch even when uptime continues."""
        self._reconnects += 1
        self._drop_pair()
        self._pending = 'FC_RECONNECT'

    def assess(self, sample, cache, *, now):
        now = _number(now)
        session = self.session_id
        if not isinstance(sample, OpticalSample) or sample.frame != FRAME:
            return self._unknown('BAD_FRAME', now, session)
        try:
            acquired = _number(sample.acquired_at)
            x_m, y_m, yaw = _number(sample.x_m), _number(sample.y_m), _number(sample.yaw_rad)
            marker = int(sample.marker)
        except (TypeError, ValueError):
            self._drop_pair()
            return self._unknown('LOCALIZATION_LOST', now, self.session_id)
        if sample.fresh is not True:
            self._drop_pair()
            return self._unknown('LOCALIZATION_LOST', now, self.session_id, optical=acquired)
        if marker not in MARKERS:
            return self._unknown('BAD_MARKER', now, session, optical=acquired)
        age = now - acquired
        if age < 0 or age > self.max_pose_age_s:
            self._drop_pair()
            return self._unknown('STALE_OPTICAL', now, self.session_id, optical=acquired)
        if self._last_acquired is not None and acquired == self._last_acquired:
            return self._unknown('DUPLICATE_SAMPLE', now, session, optical=acquired)
        if self._previous is not None and acquired < self._previous.acquired_at:
            return self._unknown('NON_MONOTONIC', now, session, optical=acquired)

        rates, rate_reason = read_body_rates(cache)
        if rates is None:
            if rate_reason == 'FOREIGN_SOURCE':
                return self._unknown('FOREIGN_SOURCE', now, session, optical=acquired)
            if rate_reason == 'MISSING_GYRO':
                self._accept(acquired, marker, x_m, y_m, yaw, None)
                return self._unknown('MISSING_GYRO', now, self.session_id, optical=acquired)
            return self._unknown(rate_reason or 'INVALID_BODY_RATE', now, session, optical=acquired)

        if self._source is not None and rates.source != self._source:
            return self._unknown('FOREIGN_SOURCE', now, self.session_id, optical=acquired)
        boot = self._boot.observe(rates.time_boot_ms, sysid=rates.source[0], compid=rates.source[1])
        if boot['reason'] == 'foreign_source':
            return self._unknown('FOREIGN_SOURCE', now, self.session_id, optical=acquired)
        if boot['reason'] == 'untrusted_uptime':
            self._drop_pair()
            return self._unknown('UNTRUSTED_UPTIME', now, self.session_id, optical=acquired, rates=rates)
        if self._source is None:
            self._source = rates.source
        if boot['reboot']:
            self._drop_pair()
            self._pending = None
            usable = self._attitude_reason(rates, acquired, now) is None
            self._accept(acquired, marker, x_m, y_m, yaw, rates if usable else None)
            return self._unknown('FC_REBOOT', now, self.session_id, optical=acquired, rates=rates)

        attitude_reason = self._attitude_reason(rates, acquired, now)
        current = OpticalPose(acquired, marker, x_m, y_m, yaw)
        if attitude_reason is not None:
            if attitude_reason not in ('REUSED_ATTITUDE', 'NON_MONOTONIC'):
                self._accept(acquired, marker, x_m, y_m, yaw, rates)
            return self._unknown(attitude_reason, now, self.session_id, optical=acquired, rates=rates)

        if self._pending is not None:
            self._pending = None
            self._accept(acquired, marker, x_m, y_m, yaw, rates)
            return self._unknown('FC_RECONNECT', now, self.session_id, optical=acquired, rates=rates)

        previous = self._previous
        if previous is None:
            self._accept(acquired, marker, x_m, y_m, yaw, rates)
            return self._unknown('INSUFFICIENT_PAIR', now, self.session_id, optical=acquired, rates=rates)
        if previous.marker != marker:
            self._accept(acquired, marker, x_m, y_m, yaw, rates)
            return self._unknown('UNCONFIRMED_HANDOFF', now, self.session_id, optical=acquired, rates=rates)
        jump = math.hypot(current.x_m - previous.x_m, current.y_m - previous.y_m)
        if not math.isfinite(jump) or jump > self.max_jump_m:
            self._accept(acquired, marker, x_m, y_m, yaw, rates)
            return self._unknown('POSITION_JUMP', now, self.session_id, optical=acquired, rates=rates)
        dt = acquired - previous.acquired_at
        if dt > self.max_pose_age_s:
            self._accept(acquired, marker, x_m, y_m, yaw, rates)
            return self._unknown('POSE_GAP', now, self.session_id, optical=acquired, rates=rates)

        gyro = GyroSample(rates.received_at, rates.roll_rad_s, rates.pitch_rad_s, rates.yaw_rad_s)
        twist = estimate_planar_twist(
            previous, current, gyro, now=now,
            max_pose_age_s=self.max_pose_age_s, max_gyro_skew_s=self.max_skew_s,
        )
        self._accept(acquired, marker, x_m, y_m, yaw, rates)
        if twist is None:
            return self._unknown('TWIST_REJECTED', now, self.session_id, optical=acquired, rates=rates)
        return VelocityResult(
            'VALID', '', twist.forward_m_s, twist.right_m_s, twist.acquired_at,
            twist.roll_rad_s, twist.pitch_rad_s, twist.yaw_rad_s,
            boot['boot_ms'], rates.received_at, rates.source, self.session_id,
            'UNCONFIRMED', None,
        )

    def _attitude_reason(self, rates, acquired, now):
        if rates.received_at > now:
            return 'NON_MONOTONIC'
        if now - rates.received_at > self.max_pose_age_s:
            return 'STALE_ATTITUDE'
        if abs(rates.received_at - acquired) > self.max_skew_s:
            return 'EXCESS_SKEW'
        key = (rates.received_at, rates.time_boot_ms)
        if self._last_attitude == key:
            return 'REUSED_ATTITUDE'
        if self._last_attitude is not None and rates.received_at < self._last_attitude[0]:
            return 'NON_MONOTONIC'
        return None

    def _accept(self, acquired, marker, x_m, y_m, yaw, rates):
        self._previous = OpticalPose(acquired, marker, x_m, y_m, yaw)
        self._last_acquired = acquired
        if rates is not None:
            self._last_attitude = (rates.received_at, rates.time_boot_ms)

    def _drop_pair(self):
        self._previous = None
        self._last_acquired = None
        self._last_attitude = None

    def _unknown(self, reason, now, session, *, optical=None, rates=None):
        return VelocityResult(
            'UNKNOWN', reason, None, None, None, None, None, None,
            None if rates is None else rates.time_boot_ms,
            None if rates is None else rates.received_at,
            None if rates is None else rates.source,
            session, 'UNCONFIRMED', None,
        )


class StationaryWindow:
    """Optical position window that starts after an explicit stop request.

    Bounds are caller arguments. CONFIRMED means the supplied window was
    quiet. It is not a physical stop and not a production acceptance.
    """

    def __init__(self, *, min_duration_s, max_span_m, max_gap_s, max_jump_m):
        self.min_duration_s = _positive(min_duration_s)
        self.max_span_m = _positive(max_span_m)
        self.max_gap_s = _positive(max_gap_s)
        self.max_jump_m = _positive(max_jump_m)
        self._stop_at = None
        self._samples = []
        self._annulled = None
        self._session = None
        self._marker = None

    def note_stop(self, at):
        self._stop_at = _number(at)
        self._samples = []
        self._annulled = None
        self._session = None
        self._marker = None

    def observe(self, sample, *, session, handoff_confirmed=False):
        if self._stop_at is None:
            return self._result('UNKNOWN', 'NO_STOP_REQUEST')
        if self._annulled is not None:
            return self._result('UNKNOWN', self._annulled)
        if not isinstance(sample, OpticalSample) or sample.fresh is not True or sample.frame != FRAME:
            return self._annul('LOCALIZATION_LOST')
        try:
            acquired = _number(sample.acquired_at)
            x_m, y_m = _number(sample.x_m), _number(sample.y_m)
        except (TypeError, ValueError):
            return self._annul('LOCALIZATION_LOST')
        if acquired <= self._stop_at:
            return self._result('UNKNOWN', 'BEFORE_STOP_REQUEST')
        if self._session is None:
            self._session = session
        elif session != self._session:
            return self._annul('SESSION_CHANGED')
        if self._marker is None:
            self._marker = sample.marker
        elif sample.marker != self._marker:
            if handoff_confirmed is not True:
                return self._annul('UNCONFIRMED_HANDOFF')
            self._marker = sample.marker
        if self._samples and acquired == self._samples[-1][0]:
            return self._status()
        if self._samples and acquired < self._samples[-1][0]:
            return self._annul('NON_MONOTONIC')
        if self._samples and acquired - self._samples[-1][0] > self.max_gap_s:
            return self._annul('DISCONTINUOUS')
        if self._samples:
            jump = math.hypot(x_m - self._samples[-1][1], y_m - self._samples[-1][2])
            if jump > self.max_jump_m:
                return self._annul('POSITION_JUMP')
        self._samples.append((acquired, x_m, y_m))
        return self._status()

    def _annul(self, reason):
        self._samples = []
        self._annulled = reason
        return self._result('UNKNOWN', reason)

    def _status(self):
        if len(self._samples) < 2:
            return self._result('UNKNOWN', 'WINDOW_INCOMPLETE')
        duration = self._samples[-1][0] - self._samples[0][0]
        span = 0.0
        for left in self._samples:
            for right in self._samples:
                span = max(span, math.hypot(left[1] - right[1], left[2] - right[2]))
        if span > self.max_span_m:
            return self._result('NOT_STATIONARY', 'SPAN', duration, span)
        if duration < self.min_duration_s:
            return self._result('UNKNOWN', 'WINDOW_INCOMPLETE', duration, span)
        return self._result('CONFIRMED', '', duration, span)

    def _result(self, state, reason, duration=None, span=None):
        return StationaryResult(state, reason, 'UNKNOWN', False, duration, span)


def _number(value):
    if type(value) is bool or type(value) not in (int, float):
        raise ValueError(value)
    if not math.isfinite(value):
        raise ValueError(value)
    return float(value)


def _positive(value):
    number = _number(value)
    if number <= 0:
        raise ValueError(value)
    return number


def _field(message, name):
    if isinstance(message, dict):
        return message[name]
    return getattr(message, name)


def _source(message):
    if isinstance(message, dict):
        return int(message['sysid']), int(message['compid'])
    return int(message.get_srcSystem()), int(message.get_srcComponent())


def _kind(message):
    if isinstance(message, dict):
        return message.get('type')
    getter = getattr(message, 'get_type', None)
    return getter() if getter is not None else None
