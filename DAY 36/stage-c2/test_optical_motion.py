"""Stage C2 optical motion tests. Mock sink only."""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'prep'))
sys.path.insert(0, str(ROOT))

from along_track import along_of, axis_from_endpoints  # noqa: E402
from mission_backend import (  # noqa: E402
    ADMISSION,
    HOME,
    MissionBackend,
    MissionRejected,
    MockMotionSink,
    home_target_route,
)
from pose_transform_2d import CAMERA_YAW_OFFSET_DEG, camera_to_rover_pose  # noqa: E402

_AXIS = axis_from_endpoints(HOME, {'x': 2.0, 'y': 0.0})


def optical(x, acquired, *, y=0.0, yaw=0.0, marker=23, age=0.05, fresh=True,
            gyro=True, fc=True, reason=None, camera=None, pose_age=None,
            brake_physical=None):
    now = acquired + age
    sample = {
        'now': now,
        'pose_fresh': fresh,
        'pose_age_s': age if pose_age is None else pose_age,
        'reason': 'VALID_POSE' if reason is None else reason,
        'marker': marker,
        'optical_measurement': {
            'acquired_at': acquired,
            'age_s': age,
            'fresh': fresh,
            'source_marker': marker,
        },
    }
    if camera is not None:
        sample['camera_x'], sample['camera_y'], sample['camera_yaw'] = camera
    else:
        sample['rover_world_x'] = x
        sample['rover_world_y'] = y
        sample['rover_yaw'] = yaw
    if brake_physical is not None:
        sample['brake_physical'] = brake_physical
    if gyro:
        sample['gyro'] = {
            'measured_at': acquired,
            'roll_rad_s': 0.0,
            'pitch_rad_s': 0.0,
            'yaw_rad_s': 0.0,
        }
    if fc:
        sample['fc'] = {'disarmed': True, 'heartbeat_age_s': 0.1}
    return sample


class Owner:
    def __init__(self):
        self.stop_latch = False
        self.movement_allowed = False
        self.serial_writes = 0

    def write_serial(self, *_args):
        self.serial_writes += 1


def admitted(owner=None):
    backend = MissionBackend(owner)
    if owner is not None:
        backend.attach_owner(owner)
    backend.activate_isolated_test()
    backend.prepare(home_target_route())
    backend.admit(ADMISSION)
    backend.start()
    return backend


class Clock:
    def __init__(self, backend):
        self.backend = backend
        self.t = 10.0

    def tick(self, x, **kwargs):
        status = self.backend.tick(optical(x, self.t, **kwargs))
        self.t += 0.1
        return status


class OpticalMotionTests(unittest.TestCase):
    def test_absolute_optical_pose(self):
        rover_x, rover_y, rover_yaw = camera_to_rover_pose(0.0, 0.0, CAMERA_YAW_OFFSET_DEG)
        backend = admitted()
        status = backend.tick(optical(
            None, 1.0, camera=(0.0, 0.0, CAMERA_YAW_OFFSET_DEG),
        ))
        expected = along_of({'x': rover_x, 'y': rover_y}, HOME, _AXIS)
        self.assertAlmostEqual(status['along_m'], expected, places=6)
        self.assertAlmostEqual(rover_yaw, 0.0, places=6)
        self.assertEqual(status['speed_state'], 'UNKNOWN')

    def test_along_track_projection(self):
        backend = admitted()
        status = backend.tick(optical(1.0, 1.0, y=0.25))
        self.assertAlmostEqual(status['along_m'], 1.0, places=6)
        self.assertAlmostEqual(
            along_of({'x': 1.0, 'y': 0.25}, HOME, _AXIS), 1.0, places=6,
        )

    def test_route_home_target_home(self):
        backend = admitted()
        clock = Clock(backend)
        clock.tick(0.0)
        departed = clock.tick(0.0)
        self.assertEqual(departed['reached'], [0.0])
        self.assertGreater(departed['sink_duty'], 0.0)
        self.assertTrue(departed['stop_confirmed'])
        x = 0.08
        while x < 1.93:
            clock.tick(round(x, 2))
            x += 0.08
        waiting = clock.tick(1.96)
        self.assertEqual(waiting['reached'], [0.0])
        self.assertEqual(waiting['sink_duty'], 0.0)
        self.assertFalse(waiting['stop_confirmed'])
        self.assertTrue(all(duty >= 0.0 for duty in backend.sink.writes))
        stopped = clock.tick(1.96)
        self.assertEqual(stopped['reached'], [0.0, 2.0])
        self.assertEqual(stopped['sink_duty'], 0.0)
        self.assertFalse(stopped['reverse_admitted'])
        self.assertTrue(stopped['stop_confirmed'])
        x = 1.88
        while x > 0.05:
            clock.tick(round(x, 2))
            x -= 0.08
        clock.tick(0.04)
        clock.tick(0.0)
        arrived = clock.tick(0.0)
        self.assertEqual(arrived['state'], 'running')
        self.assertEqual(arrived['brake_request'], 'APPLY')
        self.assertEqual(arrived['brake_state'], 'UNKNOWN')
        done = clock.tick(0.0, brake_physical='APPLIED')
        self.assertEqual(done['state'], 'completed')
        self.assertEqual(done['reached'], [0.0, 2.0, 0.0])
        self.assertEqual(done['sink_duty'], 0.0)
        self.assertTrue(done['stop_confirmed'])
        self.assertLessEqual(max(abs(duty) for duty in backend.sink.writes), 0.02)

    def test_reverse_blocked_until_stop(self):
        backend = admitted()
        clock = Clock(backend)
        clock.tick(0.0)
        clock.tick(0.0)
        x = 0.08
        while x < 1.93:
            clock.tick(round(x, 2))
            x += 0.08
        waiting = clock.tick(1.96)
        self.assertEqual(waiting['sink_duty'], 0.0)
        held = clock.tick(1.96, gyro=False)
        self.assertEqual(held['speed_state'], 'UNKNOWN')
        self.assertFalse(held['stop_confirmed'])
        self.assertEqual(held['reached'], [0.0])
        self.assertEqual(held['sink_duty'], 0.0)
        self.assertTrue(all(duty >= 0.0 for duty in backend.sink.writes))

    def test_unknown_speed_does_not_confirm_stop(self):
        backend = admitted()
        clock = Clock(backend)
        first = clock.tick(0.0, gyro=False)
        second = clock.tick(0.0, gyro=False)
        self.assertEqual(first['speed_state'], 'UNKNOWN')
        self.assertEqual(second['speed_state'], 'UNKNOWN')
        self.assertFalse(second['stop_confirmed'])
        self.assertEqual(second['reached'], [])
        self.assertEqual(second['sink_duty'], 0.0)
        self.assertEqual(second['state'], 'running')
        fresh = admitted()
        flat = fresh.tick({'x': 0.0, 'y': 0.0, 'yaw_deg': 0.0, 'fresh': True})
        self.assertEqual(flat['speed_state'], 'UNKNOWN')
        self.assertFalse(flat['stop_confirmed'])
        self.assertEqual(flat['reached'], [])
        self.assertEqual(flat['sink_duty'], 0.0)
        unconfirmed = admitted()
        clock = Clock(unconfirmed)
        clock.tick(0.0, fc=False)
        held = clock.tick(0.0, fc=False)
        self.assertEqual(held['speed_state'], 'UNKNOWN')
        self.assertFalse(held['stop_confirmed'])
        self.assertEqual(held['reached'], [])

    def test_duplicate_and_stale_pose(self):
        backend = admitted()
        first = backend.tick(optical(0.2, 5.0))
        self.assertEqual(first['state'], 'running')
        again = backend.tick(optical(0.2, 5.0))
        self.assertEqual(again['note'], 'DUPLICATE_POSE')
        self.assertEqual(again['speed_state'], 'UNKNOWN')
        self.assertFalse(again['stop_confirmed'])
        self.assertEqual(again['state'], 'running')
        stale = backend.tick(optical(0.2, 5.0, age=0.5))
        self.assertEqual(stale['state'], 'fault')
        self.assertEqual(stale['reason'], 'INVALID_POSE')
        self.assertEqual(stale['sink_duty'], 0.0)
        later = backend.tick(optical(0.2, 9.0))
        self.assertEqual(later['state'], 'fault')

    def test_measurement_time_not_poll_time(self):
        backend = admitted()
        sample = optical(0.0, 1.0, age=0.01)
        sample['now'] = 5.0
        sample['pose_age_s'] = 0.01
        status = backend.tick(sample)
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'INVALID_POSE')

    def test_localization_loss(self):
        backend = admitted()
        clock = Clock(backend)
        clock.tick(0.2)
        lost = clock.tick(0.2, fresh=False, reason='LOST')
        self.assertEqual(lost['state'], 'fault')
        self.assertEqual(lost['sink_duty'], 0.0)
        self.assertIsNone(backend._previous)
        resumed = clock.tick(0.2)
        self.assertEqual(resumed['state'], 'fault')
        self.assertEqual(resumed['reached'], [])

    def test_jump_and_marker_handoff(self):
        jumped = admitted()
        clock = Clock(jumped)
        clock.tick(1.0)
        status = clock.tick(1.2)
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['sink_duty'], 0.0)

        handed = admitted()
        clock = Clock(handed)
        clock.tick(1.0, marker=23)
        status = clock.tick(1.05, marker=24)
        self.assertEqual(status['state'], 'running')
        self.assertEqual(status['speed_state'], 'UNKNOWN')
        self.assertFalse(status['stop_confirmed'])
        self.assertEqual(status['reached'], [])

    def test_stop_and_fault(self):
        owner = Owner()
        backend = admitted(owner)
        clock = Clock(backend)
        clock.tick(0.4)
        backend.stop()
        stopped = clock.tick(0.5)
        self.assertEqual(stopped['state'], 'aborted')
        self.assertEqual(stopped['reason'], 'STOP')
        self.assertEqual(stopped['sink_duty'], 0.0)
        self.assertEqual(owner.serial_writes, 0)

        other = admitted()
        clock = Clock(other)
        clock.tick(0.4)
        fault = other.tick({'optical_measurement': {}})
        self.assertEqual(fault['state'], 'fault')
        self.assertEqual(fault['sink_duty'], 0.0)
        self.assertEqual(clock.tick(0.4)['state'], 'fault')

        latched = Owner()
        gated = admitted(latched)
        clock = Clock(gated)
        clock.tick(0.4)
        latched.stop_latch = True
        status = clock.tick(0.48)
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['sink_duty'], 0.0)

    def test_mock_sink_isolation(self):
        backend = admitted()
        self.assertIs(type(backend.sink), MockMotionSink)
        self.assertFalse(hasattr(backend.sink, 'write_serial'))
        self.assertFalse(hasattr(backend.sink, 'send_mavlink'))
        with self.assertRaises(MissionRejected):
            backend.sink.write(0.05)
        status = backend.tick(optical(0.0, 1.0))
        self.assertFalse(status['real_hardware'])
        self.assertFalse(status['movement_allowed'])
        for path in (
            ROOT / 'DAY 36' / 'stage-c1' / 'mission_backend.py',
            ROOT / 'DAY 36' / 'stage-c2' / 'odometry_twist.py',
        ):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.append(node.module.split('.')[0])
            for banned in ('serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio'):
                self.assertNotIn(banned, imported)


if __name__ == '__main__':
    unittest.main()
