"""Targeted Stage C1 tests. No hardware."""
from __future__ import annotations

import ast
import math
import unittest
from pathlib import Path

from mission_backend import (
    ADMISSION,
    MissionBackend,
    MissionRejected,
    MissionState,
    home_target_route,
)


def pose(x, speed=0.0, *, fresh=True, yaw=0.0, brake_physical=None):
    sample = {'x': x, 'y': 0.0, 'yaw_deg': yaw, 'speed_m_s': speed, 'fresh': fresh}
    if brake_physical is not None:
        sample['brake_physical'] = brake_physical
    return sample


class Owner:
    def __init__(self):
        self.stop_latch = False
        self.movement_allowed = False
        self.serial_writes = 0
        self.mavlink_writes = 0

    def write_serial(self, *_args):
        self.serial_writes += 1

    def send_mavlink(self, *_args):
        self.mavlink_writes += 1


def admitted(owner=None):
    backend = MissionBackend(owner)
    if owner is not None:
        backend.attach_owner(owner)
    backend.activate_isolated_test()
    backend.prepare(home_target_route())
    backend.admit(ADMISSION)
    return backend


class MissionBackendTests(unittest.TestCase):
    def test_accept_valid_mission(self):
        owner = Owner()
        backend = MissionBackend(owner)
        backend.attach_owner(owner)
        self.assertFalse(backend.enabled)
        with self.assertRaises(MissionRejected):
            backend.prepare(home_target_route())
        backend.activate_isolated_test()
        mission_id = backend.prepare(home_target_route())
        self.assertEqual(backend.state, MissionState.PREPARED)
        self.assertEqual(len(mission_id), 32)
        self.assertFalse(owner.movement_allowed)

    def test_reject_invalid_route(self):
        backend = MissionBackend()
        backend.activate_isolated_test()
        for route in (
            {'frame': 'HOME_FRONT_DATUM', 'points': [{'x': 0, 'y': 0}, {'x': 3, 'y': 0}, {'x': 0, 'y': 0}]},
            {'frame': 'HOME_FRONT_DATUM', 'points': [{'x': 0, 'y': 0}, {'x': 2, 'y': 0}]},
            {'frame': 'OTHER', 'points': [{'x': 0, 'y': 0}, {'x': 2, 'y': 0}, {'x': 0, 'y': 0}]},
            {'frame': 'HOME_FRONT_DATUM', 'points': [{'x': 0, 'y': 0}, {'x': 2, 'y': 1}, {'x': 0, 'y': 0}]},
            {},
        ):
            with self.assertRaises(MissionRejected):
                backend.prepare(route)
        self.assertEqual(backend.state, MissionState.INACTIVE)

    def test_route_0_2_0_and_wait_for_stop(self):
        owner = Owner()
        backend = admitted(owner)
        backend.start()
        backend.tick(pose(0.0, 0.0))
        self.assertEqual(backend.reached, [0.0])
        self.assertGreater(backend.sink.duty, 0.0)
        self.assertLessEqual(backend.sink.duty, 0.02)
        backend.tick(pose(1.96, 0.1))
        self.assertEqual(backend.last_note, 'WAIT_STOP_BEFORE_REVERSAL')
        self.assertEqual(backend.sink.duty, 0.0)
        self.assertEqual(backend.reached, [0.0])
        backend.tick(pose(1.96, 0.0))
        self.assertEqual(backend.reached, [0.0, 2.0])
        self.assertEqual(backend.sink.duty, 0.0)
        self.assertFalse(backend.reverse_admitted)
        backend.tick(pose(1.0, -0.1))
        self.assertEqual(backend.state, MissionState.RUNNING)
        self.assertEqual(backend.sink.duty, 0.0)
        waiting = backend.tick(pose(0.0, 0.0))
        self.assertEqual(waiting['state'], 'running')
        self.assertEqual(waiting['brake_request'], 'APPLY')
        self.assertEqual(waiting['brake_state'], 'UNKNOWN')
        status = backend.tick(pose(0.0, 0.0, brake_physical='APPLIED'))
        self.assertEqual(status['state'], 'completed')
        self.assertEqual(status['reached'], [0.0, 2.0, 0.0])
        self.assertEqual(status['sink_duty'], 0.0)
        self.assertFalse(status['movement_allowed'])
        self.assertFalse(status['real_hardware'])
        self.assertEqual(owner.serial_writes, 0)
        self.assertEqual(owner.mavlink_writes, 0)

    def test_stop_aborts_and_zeroes(self):
        backend = admitted()
        backend.start()
        backend.tick(pose(0.0, 0.0))
        backend.stop()
        status = backend.tick(pose(1.0, 0.1))
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['reason'], 'STOP')
        self.assertEqual(status['sink_duty'], 0.0)

    def test_owner_stop_latch_aborts(self):
        owner = Owner()
        backend = admitted(owner)
        backend.start()
        backend.tick(pose(0.0, 0.0))
        owner.stop_latch = True
        status = backend.tick(pose(1.0, 0.1))
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(backend.sink.duty, 0.0)
        self.assertEqual(owner.serial_writes, 0)

    def test_invalid_pose_faults_without_resume(self):
        backend = admitted()
        backend.start()
        backend.tick(pose(0.0, 0.0))
        status = backend.tick(pose(1.0, fresh=False))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['sink_duty'], 0.0)
        again = backend.tick(pose(1.2, 0.0))
        self.assertEqual(again['state'], 'fault')
        self.assertEqual(again['sink_duty'], 0.0)
        with self.assertRaises(MissionRejected):
            backend.start()
        nan = backend.tick({'x': math.nan, 'y': 0.0, 'yaw_deg': 0.0, 'speed_m_s': 0.0, 'fresh': True})
        self.assertEqual(nan['state'], 'fault')

    def test_repeat_start_and_parallel_mission_rejected(self):
        backend = admitted()
        backend.start()
        with self.assertRaises(MissionRejected):
            backend.start()
        with self.assertRaises(MissionRejected):
            backend.prepare(home_target_route())
        self.assertEqual(backend.state, MissionState.RUNNING)
        owner = Owner()
        first = MissionBackend(owner)
        first.attach_owner(owner)
        with self.assertRaises(MissionRejected):
            MissionBackend(owner).attach_owner(owner)

    def test_no_automatic_restart_after_fault(self):
        backend = admitted()
        backend.start()
        backend.tick(pose(0.0, 0.0))
        backend.tick(pose(1.0, fresh=False))
        self.assertNotIn('controller.reset', Path(__file__).with_name('mission_backend.py').read_text(encoding='utf-8'))
        backend.tick(pose(0.2, 0.0))
        self.assertEqual(backend.state, MissionState.FAULT)
        self.assertEqual(backend.sink.duty, 0.0)

    def test_sink_has_no_hardware_access(self):
        source = Path(__file__).with_name('mission_backend.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        banned = {'serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio'}
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                found.add(node.module.split('.')[0])
        self.assertTrue(banned.isdisjoint(found))
        backend = admitted()
        self.assertEqual(type(backend.sink).__name__, 'MockMotionSink')
        self.assertFalse(hasattr(backend.sink, 'write_serial'))
        self.assertFalse(hasattr(backend.sink, 'send_mavlink'))
        with self.assertRaises(MissionRejected):
            backend.sink.write(0.05)


if __name__ == '__main__':
    unittest.main()
