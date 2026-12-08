"""Stage C3 mission safety tests. Mock duty and mock brake requests only."""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))

from mission_backend import (  # noqa: E402
    ADMISSION,
    MissionBackend,
    MissionRejected,
    MockBrakeSink,
    MockMotionSink,
    home_target_route,
)


def pose(x, speed=0.0, **extra):
    sample = {'x': x, 'y': 0.0, 'yaw_deg': 0.0, 'speed_m_s': speed, 'fresh': True}
    sample.update(extra)
    return sample


def optical(x, acquired, *, age=0.05, fresh=True, reason='VALID_POSE', gyro=None, **extra):
    sample = {
        'now': acquired + age,
        'pose_fresh': fresh,
        'pose_age_s': age,
        'reason': reason,
        'marker': 23,
        'rover_world_x': x,
        'rover_world_y': 0.0,
        'rover_yaw': 0.0,
        'optical_measurement': {
            'acquired_at': acquired,
            'age_s': age,
            'fresh': fresh,
            'source_marker': 23,
        },
        'fc': {'disarmed': True, 'heartbeat_age_s': 0.1},
    }
    if isinstance(gyro, dict):
        sample['gyro'] = gyro
    sample.update(extra)
    return sample


class Owner:
    def __init__(self):
        self.stop_latch = False
        self.movement_allowed = False
        self.serial_writes = 0

    def write_serial(self, *_args):
        self.serial_writes += 1


def running(owner=None):
    backend = MissionBackend(owner)
    if owner is not None:
        backend.attach_owner(owner)
    backend.activate_isolated_test()
    backend.prepare(home_target_route())
    backend.admit(ADMISSION)
    backend.start()
    return backend


def at_target(backend):
    backend.tick(pose(0.0, 0.0))
    backend.tick(pose(1.96, 0.1))
    return backend.tick(pose(1.96, 0.0))


def at_home_gate(backend):
    at_target(backend)
    backend.tick(pose(1.0, -0.1))
    return backend.tick(pose(0.0, 0.0))


class MissionSafetyTests(unittest.TestCase):
    def test_target_stop_blocks_reverse(self):
        backend = running()
        status = at_target(backend)
        self.assertEqual(status['reached'], [0.0, 2.0])
        self.assertEqual(status['sink_duty'], 0.0)
        self.assertTrue(status['stop_confirmed'])
        self.assertFalse(status['reverse_admitted'])
        self.assertEqual(status['reason'], 'REVERSE_BLOCKED_PENDING_ACCEPTANCE')
        self.assertTrue(all(duty >= 0.0 for duty in backend.sink.writes))
        self.assertEqual(backend.arm_calls, 0)
        self.assertEqual(backend.release_calls, 0)
        self.assertEqual(backend.reset_calls, 0)
        self.assertEqual(backend.state.value, 'running')

    def test_home_completion_needs_independent_brake(self):
        backend = running()
        waiting = at_home_gate(backend)
        self.assertEqual(waiting['state'], 'running')
        self.assertEqual(waiting['sink_duty'], 0.0)
        self.assertEqual(waiting['brake_request'], 'APPLY')
        self.assertEqual(waiting['brake_state'], 'UNKNOWN')
        self.assertFalse(waiting['stop_confirmed'])
        self.assertEqual(backend.brakes.requests, ['APPLY'])
        for marker in (
            {'brake_ack': True},
            {'pwm': 999},
            {'dispatch': 'OK'},
        ):
            status = backend.tick(pose(0.0, 0.0, **marker))
            self.assertEqual(status['state'], 'running')
            self.assertEqual(status['brake_state'], 'UNKNOWN')
            self.assertEqual(backend.brakes.requests, ['APPLY'])
        done = backend.tick(pose(0.0, 0.0, brake_physical='APPLIED'))
        self.assertEqual(done['state'], 'completed')
        self.assertEqual(done['reached'], [0.0, 2.0, 0.0])
        self.assertEqual(done['sink_duty'], 0.0)
        self.assertEqual(done['physical_stop'], 'UNKNOWN')
        self.assertTrue(done['stop_confirmed'])

    def test_missing_brake_confirmation(self):
        backend = running()
        at_home_gate(backend)
        status = backend.tick(pose(0.0, 0.0, brake_channel='UNAVAILABLE'))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'BRAKE_UNCONFIRMED')
        self.assertEqual(status['brake_state'], 'UNKNOWN')
        self.assertEqual(status['command_delivery'], 'UNKNOWN')
        self.assertFalse(status['admission_valid'])

    def test_stop_and_bumper(self):
        owner = Owner()
        backend = running(owner)
        backend.tick(pose(0.4, 0.1))
        backend.stop()
        stopped = backend.tick(pose(0.5, 0.1))
        self.assertEqual(stopped['state'], 'aborted')
        self.assertEqual(stopped['reason'], 'STOP')
        self.assertEqual(stopped['sink_duty'], 0.0)
        self.assertEqual(stopped['brake_request'], 'APPLY')
        self.assertEqual(stopped['brake_state'], 'UNKNOWN')
        self.assertFalse(stopped['admission_valid'])
        self.assertEqual(owner.serial_writes, 0)
        later = backend.tick(pose(0.5, 0.0))
        self.assertEqual(later['state'], 'aborted')

        bumper = running()
        bumper.tick(pose(0.4, 0.1))
        status = bumper.tick(pose(0.4, 0.0, contact='PRESSED'))
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['reason'], 'BUMPER')
        self.assertEqual(status['sink_duty'], 0.0)
        self.assertNotEqual(status['brake_state'], 'APPLIED')

        inhibited = running()
        inhibited.tick(pose(0.4, 0.1))
        status = inhibited.tick(pose(0.4, 0.0, inhibit=True))
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['reason'], 'INHIBIT')

    def test_localization_stale_and_jump(self):
        lost = running()
        lost.tick(optical(0.2, 1.0))
        status = lost.tick(optical(0.2, 1.1, fresh=False, reason='LOST'))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'INVALID_POSE')
        self.assertFalse(status['admission_valid'])
        self.assertEqual(lost.tick(optical(0.2, 2.0))['state'], 'fault')

        stale = running()
        stale.tick(optical(0.2, 1.0))
        status = stale.tick(optical(0.2, 1.1, age=0.5))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['sink_duty'], 0.0)

        jumped = running()
        jumped.tick(optical(1.0, 1.0))
        status = jumped.tick(optical(1.2, 1.1))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'INVALID_POSE')
        self.assertEqual(jumped.tick(optical(1.2, 1.2))['state'], 'fault')

    def test_unknown_velocity(self):
        backend = running()
        first = backend.tick(optical(0.0, 1.0))
        second = backend.tick(optical(0.0, 1.1))
        self.assertEqual(first['speed_state'], 'UNKNOWN')
        self.assertEqual(second['speed_state'], 'UNKNOWN')
        self.assertFalse(second['stop_confirmed'])
        self.assertEqual(second['reached'], [])
        self.assertEqual(second['sink_duty'], 0.0)
        failed = backend.tick(pose(0.0, velocity='UNAVAILABLE'))
        self.assertEqual(failed['state'], 'fault')
        self.assertEqual(failed['reason'], 'UNKNOWN_SPEED')
        self.assertEqual(failed['speed_state'], 'UNKNOWN')
        self.assertEqual(backend.tick(pose(0.0, 0.0))['state'], 'fault')

    def test_heartbeat_loss_and_fc_reboot(self):
        heartbeat = running()
        heartbeat.tick(pose(0.4, 0.1))
        status = heartbeat.tick(pose(0.48, 0.1, fc={'disarmed': True, 'heartbeat_age_s': 5.0}))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'HEARTBEAT_LOST')
        self.assertEqual(status['command_delivery'], 'UNKNOWN')
        self.assertEqual(status['brake_state'], 'UNKNOWN')
        self.assertEqual(status['physical_stop'], 'UNKNOWN')
        self.assertEqual(heartbeat.tick(pose(0.48, 0.0, fc={'disarmed': True, 'heartbeat_age_s': 0.1}))['state'], 'fault')

        rebooted = running()
        rebooted.tick(pose(0.4, 0.1, time_boot_ms=20_000))
        status = rebooted.tick(pose(0.48, 0.1, time_boot_ms=1_000))
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['reason'], 'FC_REBOOT')
        self.assertFalse(status['admission_valid'])
        self.assertEqual(status['command_delivery'], 'UNKNOWN')
        restored = rebooted.tick(pose(0.48, 0.0, time_boot_ms=5_000))
        self.assertEqual(restored['state'], 'aborted')
        self.assertFalse(restored['admission_valid'])
        self.assertFalse(restored['auto_resume'])
        with self.assertRaises(MissionRejected):
            rebooted.start()

    def test_owner_and_ipc_failure(self):
        owner = running()
        owner.tick(pose(0.3, 0.1))
        status = owner.tick(pose(0.3, 0.1, owner_link='LOST'))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'OWNER_LOST')
        self.assertEqual(status['command_delivery'], 'UNKNOWN')
        self.assertEqual(status['brake_state'], 'UNKNOWN')
        self.assertEqual(owner.tick(pose(0.3, 0.0))['state'], 'fault')

        ipc = running()
        ipc.tick(pose(0.3, 0.1))
        status = ipc.tick(pose(0.3, 0.1, ipc='ERROR'))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'IPC_FAULT')
        self.assertEqual(status['command_delivery'], 'UNKNOWN')
        self.assertEqual(status['physical_stop'], 'UNKNOWN')

    def test_wifi_loss(self):
        backend = running()
        backend.tick(pose(0.3, 0.1))
        status = backend.tick(pose(0.3, 0.1, wifi_up=False))
        self.assertEqual(status['state'], 'fault')
        self.assertEqual(status['reason'], 'WIFI_LOST')
        self.assertEqual(status['sink_duty'], 0.0)
        self.assertEqual(status['command_delivery'], 'UNKNOWN')
        self.assertEqual(backend.tick(pose(0.3, 0.0, wifi_up=True))['state'], 'fault')

    def test_movement_permission_revoked(self):
        owner = Owner()
        backend = running(owner)
        owner.movement_allowed = True
        moving = backend.tick(pose(0.3, 0.1))
        self.assertTrue(moving['movement_allowed'])
        self.assertFalse(moving['real_hardware'])
        owner.movement_allowed = False
        status = backend.tick(pose(0.38, 0.1))
        self.assertEqual(status['state'], 'aborted')
        self.assertEqual(status['reason'], 'MOVEMENT_REVOKED')
        self.assertEqual(status['sink_duty'], 0.0)
        owner.movement_allowed = True
        restored = backend.tick(pose(0.38, 0.0))
        self.assertEqual(restored['state'], 'aborted')
        self.assertFalse(restored['auto_resume'])

    def test_delayed_ack_does_not_permit_motion(self):
        backend = running()
        status = backend.tick(pose(0.3, 0.1, ipc_ack_age_s=2.0))
        self.assertFalse(status['ack_accepted'])
        self.assertFalse(status['movement_allowed'])
        self.assertEqual(status['state'], 'running')
        backend.tick(pose(0.3, 0.1, ipc='ERROR'))
        restored = backend.tick(pose(0.3, 0.0, ipc_ack_age_s=0.1))
        self.assertEqual(restored['state'], 'fault')
        self.assertFalse(restored['movement_allowed'])
        self.assertFalse(restored['ack_accepted'])

    def test_no_automatic_resume(self):
        backend = running()
        backend.tick(pose(0.2, 0.1, fc={'heartbeat_fresh': False, 'disarmed': True, 'heartbeat_age_s': 0.1}))
        self.assertEqual(backend.state.value, 'fault')
        again = backend.tick(pose(0.2, 0.0))
        self.assertEqual(again['state'], 'fault')
        self.assertEqual(again['sink_duty'], 0.0)
        self.assertFalse(again['admission_valid'])
        self.assertFalse(again['auto_resume'])
        with self.assertRaises(MissionRejected):
            backend.start()
        self.assertEqual(backend.arm_calls, 0)
        self.assertEqual(backend.release_calls, 0)
        self.assertEqual(backend.reset_calls, 0)

    def test_mock_isolation(self):
        backend = running()
        self.assertIs(type(backend.sink), MockMotionSink)
        self.assertIs(type(backend.brakes), MockBrakeSink)
        self.assertFalse(hasattr(backend.sink, 'write_serial'))
        self.assertFalse(hasattr(backend.brakes, 'send_mavlink'))
        with self.assertRaises(MissionRejected):
            backend.sink.write(0.05)
        text = (ROOT / 'DAY 36' / 'stage-c1' / 'mission_backend.py').read_text(encoding='utf-8')
        tree = ast.parse(text)
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module.split('.')[0])
        for banned in ('serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio'):
            self.assertNotIn(banned, imported)
        telemetry = (ROOT / 'deploy_snapshot_20261116' / 'hmi' / 'web_hmi' / 'pixhawk_telemetry.py').read_text(encoding='utf-8')
        self.assertNotIn('rollspeed', telemetry)
        self.assertNotIn('yawspeed', telemetry)


if __name__ == '__main__':
    unittest.main()
