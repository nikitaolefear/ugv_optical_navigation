"""Stage D1/D2 offline tests. Mock mission outputs only."""
from __future__ import annotations

import ast
import inspect
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from linear_controller import STOP_SPEED_M_S, VESC_DUTY_LIMIT  # noqa: E402
from mission_replay import feed, isolated_backend  # noqa: E402
from odometry_twist import GyroSample, OpticalPose, estimate_planar_twist  # noqa: E402
from velocity_stationary import (  # noqa: E402
    STATIC_NOISE_XY_PEAK_TO_PEAK_M,
    StationaryWindow,
    VelocityTracker,
    optical_from_camera,
    optical_sample,
)

BOUNDS = dict(max_pose_age_s=0.2, max_skew_s=0.2, max_jump_m=0.10)


class Attitude:
    def __init__(self, boot, roll=0.0, pitch=0.0, yaw=0.0, sysid=1, compid=1):
        self.time_boot_ms = boot
        self.rollspeed = roll
        self.pitchspeed = pitch
        self.yawspeed = yaw
        self._source = (sysid, compid)

    def get_type(self):
        return 'ATTITUDE'

    def get_srcSystem(self):
        return self._source[0]

    def get_srcComponent(self):
        return self._source[1]


class Cache:
    """Same slot PixhawkTelemetry.ingest writes: messages['ATTITUDE'] = (clock, msg)."""

    def __init__(self, source=(1, 1)):
        self.messages = {}
        self.source = source

    def put(self, received, boot, **rates):
        self.messages['ATTITUDE'] = (received, Attitude(boot, **rates))


def tracker(**overrides):
    bounds = dict(BOUNDS)
    bounds.update(overrides)
    return VelocityTracker(**bounds)


def pose(acquired, x, *, y=0.0, yaw=0.0, marker=23, fresh=True):
    return optical_sample(acquired, marker, x, y, yaw, fresh=fresh)


class VelocityStationaryTests(unittest.TestCase):
    def test_bounds_are_required_and_speed_criterion_is_unchanged(self):
        self.assertRaises(TypeError, VelocityTracker)
        self.assertRaises(TypeError, StationaryWindow)
        self.assertEqual(inspect.signature(VelocityTracker.__init__).parameters['max_skew_s'].default, inspect.Parameter.empty)
        self.assertEqual(STOP_SPEED_M_S, 0.02)
        self.assertEqual(VESC_DUTY_LIMIT, 0.02)
        self.assertEqual(STATIC_NOISE_XY_PEAK_TO_PEAK_M, 0.010)

    def test_valid_pair_reuses_twist_and_keeps_production_unconfirmed(self):
        item, cache = tracker(), Cache()
        cache.put(10.0, 1000, yaw=0.01)
        first = item.assess(pose(10.0, 0.0), cache, now=10.02)
        self.assertEqual(first.state, 'UNKNOWN')
        self.assertIsNone(first.forward_m_s)
        cache.put(10.12, 1100, yaw=0.02)
        second = item.assess(pose(10.10, 0.10), cache, now=10.14)
        direct = estimate_planar_twist(
            OpticalPose(10.0, 23, 0.0, 0.0, 0.0),
            OpticalPose(10.10, 23, 0.10, 0.0, 0.0),
            GyroSample(10.12, 0.0, 0.0, 0.02),
            now=10.14, max_pose_age_s=0.2, max_gyro_skew_s=0.2,
        )
        self.assertEqual(second.state, 'VALID')
        self.assertAlmostEqual(second.forward_m_s, direct.forward_m_s, places=9)
        self.assertAlmostEqual(second.right_m_s, direct.right_m_s, places=9)
        self.assertAlmostEqual(second.forward_m_s, 1.0, places=9)
        self.assertAlmostEqual(second.yaw_rad_s, 0.02, places=9)
        self.assertEqual(second.measured_at, 10.10)
        self.assertEqual(second.attitude_received_at, 10.12)
        self.assertIsNone(second.alignment_error_s)
        self.assertEqual(second.production_velocity, 'UNCONFIRMED')
        self.assertNotEqual(second.measured_at, second.attitude_received_at)

    def test_forward_and_reverse_signs(self):
        forward = self._pair(0.0, 0.10)
        reverse = self._pair(0.10, 0.0)
        self.assertAlmostEqual(forward.forward_m_s, 1.0, places=9)
        self.assertAlmostEqual(reverse.forward_m_s, -1.0, places=9)

    def test_lateral_velocity(self):
        item, cache = tracker(), Cache()
        cache.put(10.0, 1000)
        item.assess(pose(10.0, 0.0, y=0.0), cache, now=10.02)
        cache.put(10.1, 1100)
        result = item.assess(pose(10.1, 0.0, y=0.10), cache, now=10.12)
        self.assertEqual(result.state, 'VALID')
        self.assertAlmostEqual(result.forward_m_s, 0.0, places=9)
        self.assertAlmostEqual(result.right_m_s, 1.0, places=9)

    def test_camera_pose_uses_existing_transform(self):
        item, cache = tracker(), Cache()
        first = optical_from_camera(10.0, 23, 0.0, 0.0, -7.0289256693)
        second = optical_from_camera(10.1, 23, 0.04, 0.0, -7.0289256693)
        cache.put(10.0, 1000)
        item.assess(first, cache, now=10.02)
        cache.put(10.1, 1100)
        result = item.assess(second, cache, now=10.12)
        direct = estimate_planar_twist(
            OpticalPose(first.acquired_at, first.marker, first.x_m, first.y_m, first.yaw_rad),
            OpticalPose(second.acquired_at, second.marker, second.x_m, second.y_m, second.yaw_rad),
            GyroSample(10.1, 0.0, 0.0, 0.0),
            now=10.12, max_pose_age_s=0.2, max_gyro_skew_s=0.2,
        )
        self.assertEqual(result.state, 'VALID')
        self.assertAlmostEqual(result.forward_m_s, direct.forward_m_s, places=9)
        self.assertAlmostEqual(result.right_m_s, direct.right_m_s, places=9)

    def test_missing_and_invalid_gyro_are_not_zero(self):
        item, cache = tracker(), Cache()
        cache.put(10.0, 1000)
        item.assess(pose(10.0, 0.0), cache, now=10.02)
        empty = Cache()
        missing = item.assess(pose(10.1, 0.05), empty, now=10.12)
        self.assertEqual(missing.reason, 'MISSING_GYRO')
        self.assertIsNone(missing.forward_m_s)
        self.assertNotEqual(missing.forward_m_s, 0.0)
        cache.messages['ATTITUDE'] = (10.2, Attitude(1200, roll=float('nan')))
        invalid = item.assess(pose(10.2, 0.05), cache, now=10.22)
        self.assertEqual(invalid.reason, 'INVALID_BODY_RATE')
        self.assertIsNone(invalid.forward_m_s)

    def test_stale_attitude_bad_source_and_excess_skew(self):
        item, cache = tracker(), Cache()
        cache.put(10.0, 1000)
        item.assess(pose(10.0, 0.0), cache, now=10.02)
        cache.put(9.60, 1100)
        stale = item.assess(pose(10.1, 0.02), cache, now=10.12)
        self.assertEqual(stale.reason, 'STALE_ATTITUDE')
        self.assertIsNone(stale.forward_m_s)

        foreign_cache = Cache()
        foreign_cache.put(20.0, 2000, sysid=2)
        foreign = tracker().assess(pose(20.0, 0.0), foreign_cache, now=20.02)
        self.assertEqual(foreign.reason, 'FOREIGN_SOURCE')
        self.assertIsNone(foreign.forward_m_s)

        tight, skewed = tracker(max_skew_s=0.05), Cache()
        skewed.put(30.0, 3000)
        tight.assess(pose(30.0, 0.0), skewed, now=30.02)
        skewed.put(30.25, 3100)
        called = {}
        real = sys.modules['velocity_stationary'].estimate_planar_twist

        def wrapped(*args, **kwargs):
            called['used'] = True
            return real(*args, **kwargs)

        sys.modules['velocity_stationary'].estimate_planar_twist = wrapped
        try:
            excess = tight.assess(pose(30.10, 0.02), skewed, now=30.26)
        finally:
            sys.modules['velocity_stationary'].estimate_planar_twist = real
        self.assertEqual(excess.reason, 'EXCESS_SKEW')
        self.assertIsNone(excess.forward_m_s)
        self.assertNotIn('used', called)

    def test_duplicate_frame_and_reused_attitude(self):
        item, cache = tracker(), Cache()
        cache.put(10.0, 1000)
        item.assess(pose(10.0, 0.0), cache, now=10.02)
        cache.put(10.1, 1100)
        valid = item.assess(pose(10.1, 0.04), cache, now=10.12)
        self.assertEqual(valid.state, 'VALID')
        duplicate = item.assess(pose(10.1, 0.04), cache, now=10.16)
        self.assertEqual(duplicate.reason, 'DUPLICATE_SAMPLE')
        self.assertIsNone(duplicate.forward_m_s)
        reused = item.assess(pose(10.2, 0.08), cache, now=10.22)
        self.assertEqual(reused.reason, 'REUSED_ATTITUDE')
        self.assertIsNone(reused.forward_m_s)

    def test_reboot_reconnect_handoff_and_jump(self):
        item, cache = tracker(), Cache()
        cache.put(10.0, 5000)
        item.assess(pose(10.0, 0.0), cache, now=10.02)
        cache.put(10.1, 1000)
        reboot = item.assess(pose(10.1, 0.05), cache, now=10.12)
        self.assertEqual(reboot.reason, 'FC_REBOOT')
        self.assertIsNone(reboot.forward_m_s)
        cache.put(10.2, 1200)
        after = item.assess(pose(10.2, 0.05), cache, now=10.22)
        self.assertEqual(after.state, 'VALID')
        self.assertAlmostEqual(after.forward_m_s, 0.0, places=9)

        link, link_cache = tracker(), Cache()
        link_cache.put(40.0, 4000)
        link.assess(pose(40.0, 0.0), link_cache, now=40.02)
        link_cache.put(40.1, 4100)
        moved = link.assess(pose(40.1, 0.1), link_cache, now=40.12)
        self.assertAlmostEqual(moved.forward_m_s, 1.0, places=9)
        link.note_reconnect()
        link_cache.put(40.2, 4200)
        restored = link.assess(pose(40.2, 0.2), link_cache, now=40.22)
        self.assertEqual(restored.reason, 'FC_RECONNECT')
        self.assertIsNone(restored.forward_m_s)
        link_cache.put(40.3, 4300)
        resumed = link.assess(pose(40.3, 0.2), link_cache, now=40.32)
        self.assertAlmostEqual(resumed.forward_m_s, 0.0, places=9)

        handoff, handoff_cache = tracker(), Cache()
        handoff_cache.put(50.0, 5000)
        handoff.assess(pose(50.0, 0.0, marker=23), handoff_cache, now=50.02)
        handoff_cache.put(50.1, 5100)
        changed = handoff.assess(pose(50.1, 0.04, marker=24), handoff_cache, now=50.12)
        self.assertEqual(changed.reason, 'UNCONFIRMED_HANDOFF')
        self.assertIsNone(changed.forward_m_s)
        handoff_cache.put(50.2, 5200)
        same = handoff.assess(pose(50.2, 0.04, marker=24), handoff_cache, now=50.22)
        self.assertAlmostEqual(same.forward_m_s, 0.0, places=9)

        jumped, jump_cache = tracker(), Cache()
        jump_cache.put(60.0, 6000)
        jumped.assess(pose(60.0, 0.0), jump_cache, now=60.02)
        jump_cache.put(60.1, 6100)
        leap = jumped.assess(pose(60.1, 0.20), jump_cache, now=60.12)
        self.assertEqual(leap.reason, 'POSITION_JUMP')
        self.assertIsNone(leap.forward_m_s)
        jump_cache.put(60.2, 6200)
        settled = jumped.assess(pose(60.2, 0.20), jump_cache, now=60.22)
        self.assertAlmostEqual(settled.forward_m_s, 0.0, places=9)

    def test_stationary_window_and_annulment(self):
        window = StationaryWindow(min_duration_s=0.25, max_span_m=STATIC_NOISE_XY_PEAK_TO_PEAK_M, max_gap_s=0.2, max_jump_m=0.10)
        session = ('fc', 1)
        self.assertEqual(window.observe(pose(10.0, 0.0), session=session).reason, 'NO_STOP_REQUEST')
        window.note_stop(10.0)
        early = window.observe(pose(9.90, 1.0), session=session)
        self.assertEqual(early.reason, 'BEFORE_STOP_REQUEST')
        self.assertEqual(window.observe(pose(10.10, 0.0), session=session).reason, 'WINDOW_INCOMPLETE')
        duplicate = window.observe(pose(10.10, 0.0), session=session)
        self.assertEqual(duplicate.reason, 'WINDOW_INCOMPLETE')
        self.assertEqual(window.observe(pose(10.25, 0.004), session=session).reason, 'WINDOW_INCOMPLETE')
        confirmed = window.observe(pose(10.40, 0.008), session=session)
        self.assertEqual(confirmed.state, 'CONFIRMED')
        self.assertEqual(confirmed.physical_stop, 'UNKNOWN')
        self.assertFalse(confirmed.production_confirmed)
        self.assertNotIn(confirmed.physical_stop, ('APPLY', 'RELEASE', 'APPLIED'))

        moving = StationaryWindow(min_duration_s=0.25, max_span_m=STATIC_NOISE_XY_PEAK_TO_PEAK_M, max_gap_s=0.2, max_jump_m=0.10)
        moving.note_stop(10.0)
        moving.observe(pose(10.10, 0.0), session=session)
        self.assertEqual(moving.observe(pose(10.25, 0.02), session=session).state, 'NOT_STATIONARY')

        lost = StationaryWindow(min_duration_s=0.25, max_span_m=0.01, max_gap_s=0.2, max_jump_m=0.10)
        lost.note_stop(10.0)
        lost.observe(pose(10.10, 0.0), session=session)
        self.assertEqual(lost.observe(pose(10.20, 0.0, fresh=False), session=session).reason, 'LOCALIZATION_LOST')
        self.assertEqual(lost.observe(pose(10.30, 0.0), session=session).reason, 'LOCALIZATION_LOST')

        gap = StationaryWindow(min_duration_s=0.25, max_span_m=0.01, max_gap_s=0.2, max_jump_m=0.10)
        gap.note_stop(10.0)
        gap.observe(pose(10.10, 0.0), session=session)
        self.assertEqual(gap.observe(pose(10.50, 0.0), session=session).reason, 'DISCONTINUOUS')

        other = StationaryWindow(min_duration_s=0.25, max_span_m=0.01, max_gap_s=0.2, max_jump_m=0.10)
        other.note_stop(10.0)
        other.observe(pose(10.10, 0.0), session=session)
        self.assertEqual(other.observe(pose(10.20, 0.0), session=('fc', 2)).reason, 'SESSION_CHANGED')
        self.assertEqual(other.observe(pose(10.30, 0.0, marker=24), session=session).reason, 'SESSION_CHANGED')

        leap = StationaryWindow(min_duration_s=0.25, max_span_m=0.01, max_gap_s=0.2, max_jump_m=0.10)
        leap.note_stop(10.0)
        leap.observe(pose(10.10, 0.0), session=session)
        self.assertEqual(leap.observe(pose(10.20, 0.15), session=session).reason, 'POSITION_JUMP')
        leap.note_stop(11.0)
        self.assertEqual(leap.observe(pose(11.10, 0.0), session=session).reason, 'WINDOW_INCOMPLETE')

        marker = StationaryWindow(min_duration_s=0.25, max_span_m=0.01, max_gap_s=0.2, max_jump_m=0.10)
        marker.note_stop(10.0)
        marker.observe(pose(10.10, 0.0, marker=23), session=session)
        self.assertEqual(marker.observe(pose(10.20, 0.0, marker=24), session=session).reason, 'UNCONFIRMED_HANDOFF')

    def test_backend_keeps_reverse_block_disarm_and_unknown_stop(self):
        backend = isolated_backend()
        item, cache = tracker(), Cache()
        stamp = 10.0
        boot = 20000
        x = 0.0
        item_pose = pose(stamp, x)
        cache.put(stamp, boot)
        feed(backend, item, item_pose, cache, stamp + 0.05)
        stamp, boot = stamp + 0.1, boot + 100
        cache.put(stamp, boot)
        feed(backend, item, pose(stamp, 0.0), cache, stamp + 0.05)
        x = 0.08
        while x < 1.92 + 1e-9:
            stamp, boot = stamp + 0.1, boot + 100
            cache.put(stamp, boot)
            feed(backend, item, pose(stamp, x), cache, stamp + 0.05)
            x = round(x + 0.08, 10)
        for hold in (1.96, 1.96):
            stamp, boot = stamp + 0.1, boot + 100
            cache.put(stamp, boot)
            assessment, sent, status = feed(backend, item, pose(stamp, hold), cache, stamp + 0.05)
        self.assertEqual(assessment.state, 'VALID')
        self.assertNotIn('speed_m_s', sent)
        self.assertEqual(status['reached'], [0.0, 2.0])
        self.assertEqual(status['reason'], 'REVERSE_BLOCKED_PENDING_ACCEPTANCE')
        self.assertFalse(status['reverse_admitted'])
        self.assertEqual(status['sink_duty'], 0.0)
        self.assertEqual(status['physical_stop'], 'UNKNOWN')
        self.assertTrue(all(0.0 <= duty <= 0.02 for duty in backend.sink.writes))
        self.assertEqual(backend.arm_calls, 0)
        self.assertEqual(backend.release_calls, 0)
        self.assertEqual(backend.reset_calls, 0)

        quiet = StationaryWindow(min_duration_s=0.25, max_span_m=0.01, max_gap_s=0.2, max_jump_m=0.10)
        quiet.note_stop(stamp)
        quiet.observe(pose(stamp + 0.05, 1.96), session=item.session_id)
        quiet.observe(pose(stamp + 0.20, 1.96), session=item.session_id)
        evidence = quiet.observe(pose(stamp + 0.35, 1.968), session=item.session_id)
        self.assertEqual(evidence.state, 'CONFIRMED')
        acknowledged, pose_body, acked = feed(
            backend, item, pose(stamp + 0.1, 1.96), cache, stamp + 0.15, ack_age=0.1,
        )
        self.assertTrue(acked['ack_accepted'])
        self.assertEqual(acked['physical_stop'], 'UNKNOWN')
        self.assertEqual(acked['brake_state'], 'UNKNOWN')
        self.assertNotIn('brake_physical', pose_body)
        self.assertEqual(evidence.physical_stop, 'UNKNOWN')
        self.assertIsNone(acknowledged.forward_m_s)
        backend.sink.zero()
        self.assertEqual(backend.status()['physical_stop'], 'UNKNOWN')

        blocked_backend = isolated_backend()
        blocked, blocked_cache = tracker(), Cache()
        blocked_cache.put(70.0, 7000)
        feed(blocked_backend, blocked, pose(70.0, 0.2), blocked_cache, 70.02, disarmed=False)
        blocked_cache.put(70.1, 7100, yaw=0.0)
        valid, sent, status = feed(
            blocked_backend, blocked, pose(70.1, 0.24), blocked_cache, 70.12, disarmed=False,
        )
        self.assertEqual(valid.state, 'VALID')
        self.assertIsNotNone(valid.forward_m_s)
        self.assertEqual(status['speed_state'], 'UNKNOWN')
        self.assertFalse(status['stop_confirmed'])

    def test_reboot_does_not_resume_mission(self):
        backend = isolated_backend()
        item, cache = tracker(), Cache()
        reasons = []
        for index, boot in enumerate((8000, 8200, 1000, 1200)):
            stamp = 80.0 + index * 0.1
            cache.put(stamp, boot)
            assessment, _pose, status = feed(backend, item, pose(stamp, 0.2), cache, stamp + 0.05)
            reasons.append(assessment.reason)
        self.assertEqual(reasons[2], 'FC_REBOOT')
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['reason'], 'FC_REBOOT')
        self.assertFalse(status['auto_resume'])
        self.assertFalse(status['admission_valid'])
        self.assertFalse(status['reverse_admitted'])
        self.assertIs(type(backend.sink).__name__, 'MockMotionSink')
        self.assertIs(type(backend.brakes).__name__, 'MockBrakeSink')
        self.assertFalse(backend.status()['real_hardware'])

    def test_no_actuator_access(self):
        self.assertNotIn('duty', inspect.signature(VelocityTracker.assess).parameters)
        for path in (HERE / 'velocity_stationary.py', HERE / 'mission_replay.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.append(node.module.split('.')[0])
            for banned in ('serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio', 'fcntl', 'termios', 'pixhawk_telemetry'):
                self.assertNotIn(banned, imported)

    def _pair(self, start, end):
        item, cache = tracker(), Cache()
        cache.put(10.0, 1000)
        item.assess(pose(10.0, start), cache, now=10.02)
        cache.put(10.1, 1100)
        return item.assess(pose(10.1, end), cache, now=10.12)


if __name__ == '__main__':
    unittest.main()
