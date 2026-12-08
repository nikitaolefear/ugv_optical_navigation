"""Stage D3 owner integration. Existing objects, mock outputs only."""
from __future__ import annotations

import ast
import math
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from linear_controller import VESC_DUTY_LIMIT  # noqa: E402
from mission_backend import MissionRejected, MockBrakeSink, MockMotionSink  # noqa: E402
from owner_mission import (  # noqa: E402
    ADDITIONAL_HARDWARE,
    FORWARD_ACCEPTANCE,
    OwnerMission,
    owner_flu_pose,
)
from pose_transform_2d import CAMERA_YAW_OFFSET_DEG, camera_to_rover_pose  # noqa: E402


class Attitude:
    def __init__(self, boot, roll=0.0, pitch=0.0, yaw=0.0, sysid=1, compid=1):
        self.time_boot_ms = boot
        self.rollspeed, self.pitchspeed, self.yawspeed = roll, pitch, yaw
        self._source = (sysid, compid)

    def get_type(self):
        return 'ATTITUDE'

    def get_srcSystem(self):
        return self._source[0]

    def get_srcComponent(self):
        return self._source[1]


class Heartbeat:
    def __init__(self, base_mode=0):
        self.base_mode = base_mode
        self.autopilot = 3
        self.type = 10


class Telemetry:
    """Stand-in for the Owner's existing PixhawkTelemetry cache. start() is refused."""

    def __init__(self):
        self.messages = {}
        self.source = (1, 1)
        self.state = 'READING'
        self.started = 0

    def start(self):
        self.started += 1
        raise AssertionError('telemetry start')

    def put(self, received, boot, **rates):
        self.messages['ATTITUDE'] = (received, Attitude(boot, **rates))

    def beat(self, received, armed=False):
        self.messages['HEARTBEAT'] = (received, Heartbeat(128 if armed else 0))


class Optical:
    """Stand-in for ExternalNav.snapshot / route_pose. tick and start are refused."""

    def __init__(self):
        self.tx = False
        self.sent = 0
        self.fresh = True
        self.reason = 'VALID_POSE'
        self.pose = None
        self.calls = []

    def snapshot(self):
        meas = None
        if self.pose is not None:
            meas = dict(self.pose['optical_measurement'])
            meas['age_s'] = 0.05 if self.fresh else 1.0
            meas['fresh'] = self.fresh
        return {
            'tx_enabled': self.tx,
            'sent': self.sent,
            'pose_fresh': self.fresh and self.pose is not None,
            'pose_age_s': 0.05 if self.fresh else 1.0,
            'reason': self.reason if self.fresh else 'POSE_STALE',
            'marker': None if self.pose is None else self.pose['source_marker'],
            'optical_measurement': meas,
        }

    def route_pose(self):
        if not self.fresh or self.pose is None:
            return None
        return dict(self.pose)

    def tick(self, *_args):
        self.calls.append('tick')
        raise AssertionError('ExternalNav tick')

    def start(self):
        self.calls.append('start')
        raise AssertionError('optical start')


class Owner:
    def __init__(self):
        self.stop_latch = False
        self.movement_allowed = False
        self._inhibit = False
        self.mission_backend = None

    def inhibit_blocked(self):
        return self._inhibit


class Diagnostics:
    def __init__(self, servo5=999, servo6=999, state='FRESH'):
        self.pwm = {'servo_state': state, 'servo5_raw_us': servo5, 'servo6_raw_us': servo6}

    def snapshot(self):
        return {'brake_pwm': dict(self.pwm)}


def frd(x, acquired, *, y=0.0, yaw=0.0, marker=23):
    half = math.radians(yaw) * 0.5
    return {
        'acquired_at': acquired,
        'source_marker': marker,
        'x': x,
        'y': -y,
        'q': [math.cos(half), 0.0, 0.0, math.sin(-half) if yaw else math.sin(half)],
        'optical_measurement': {
            'acquired_at': acquired,
            'source_marker': marker,
            'T_Coptical_M': [[1, 0, 0, 0]],
        },
    }


class OwnerMissionTests(unittest.TestCase):
    def test_one_owner_one_backend_and_no_second_reader(self):
        owner, telemetry, optical = Owner(), Telemetry(), Optical()
        cycle = OwnerMission(owner, telemetry, optical)
        self.assertIs(owner.mission_backend, cycle.backend)
        self.assertIs(owner.mission_cycle, cycle)
        with self.assertRaises(MissionRejected):
            OwnerMission(owner, Telemetry(), Optical())
        self.assertEqual(telemetry.started, 0)
        self.assertEqual(optical.calls, [])
        self.assertEqual(ADDITIONAL_HARDWARE, ())
        self.assertFalse(FORWARD_ACCEPTANCE['auto_return'])
        self.assertFalse(FORWARD_ACCEPTANCE['replaces_primary_mission'])
        self.assertEqual(VESC_DUTY_LIMIT, 0.02)

    def test_owner_pose_and_camera_transform(self):
        flu = owner_flu_pose(frd(1.0, 10.0, y=0.25, yaw=10.0))
        self.assertAlmostEqual(flu[0], 1.0, places=6)
        self.assertAlmostEqual(flu[1], 0.25, places=6)
        self.assertAlmostEqual(flu[2], 10.0, places=6)
        rover = camera_to_rover_pose(0.0, 0.0, CAMERA_YAW_OFFSET_DEG)
        got = owner_flu_pose({
            'camera_x': 0.0, 'camera_y': 0.0, 'camera_yaw': CAMERA_YAW_OFFSET_DEG,
        })
        self.assertEqual(got, rover)

    def test_fresh_stale_and_unknown_velocity(self):
        cycle, telemetry, optical = self._running()
        self._publish(cycle, telemetry, optical, 10.0, 0.0, 10000)
        first = cycle.cycle(10.05)
        self.assertIsNone(first['forward_m_s'])
        self.assertEqual(first['production_velocity'], 'UNCONFIRMED')
        self.assertEqual(first['stationary'], 'UNKNOWN')
        self._publish(cycle, telemetry, optical, 10.1, 0.0, 10100)
        second = cycle.cycle(10.15)
        self.assertEqual(second['velocity_state'], 'VALID')
        self.assertAlmostEqual(second['forward_m_s'], 0.0, places=6)
        self.assertEqual(second['production_velocity'], 'UNCONFIRMED')
        self.assertNotEqual(second['forward_m_s'], cycle.backend.sink.duty)
        optical.fresh = False
        stale = cycle.cycle(10.25)
        self.assertEqual(stale['mission']['state'], 'fault')
        self.assertEqual(stale['mission']['speed_state'], 'UNKNOWN')
        self.assertIsNone(stale['forward_m_s'])
        optical.fresh = True
        self._publish(cycle, telemetry, optical, 10.3, 0.0, 10300)
        later = cycle.cycle(10.35)
        self.assertEqual(later['mission']['state'], 'fault')
        self.assertFalse(later['auto_resume'])

    def test_reboot_and_reconnect_do_not_resume(self):
        cycle, telemetry, optical = self._running()
        self._publish(cycle, telemetry, optical, 20.0, 0.2, 8000)
        cycle.cycle(20.05)
        self._publish(cycle, telemetry, optical, 20.1, 0.2, 1000)
        reboot = cycle.cycle(20.15)
        self.assertEqual(reboot['mission']['state'], 'aborted')
        self.assertEqual(reboot['mission']['reason'], 'FC_REBOOT')
        self._publish(cycle, telemetry, optical, 20.2, 0.2, 1200)
        later = cycle.cycle(20.25)
        self.assertEqual(later['mission']['state'], 'aborted')
        self.assertFalse(later['mission']['auto_resume'])
        with self.assertRaises(MissionRejected):
            cycle.start()

        other, other_telemetry, other_optical = self._running()
        self._publish(other, other_telemetry, other_optical, 30.0, 0.0, 3000)
        other.cycle(30.05)
        other_telemetry.state = 'DISCONNECTED'
        lost = other.cycle(30.15)
        self.assertEqual(lost['mission']['reason'], 'OWNER_LOST')
        other_telemetry.state = 'READING'
        self._publish(other, other_telemetry, other_optical, 30.2, 0.0, 3200)
        back = other.cycle(30.25)
        self.assertEqual(back['mission']['state'], 'fault')
        self.assertFalse(back['auto_resume'])
        self.assertEqual(other_telemetry.started, 0)

    def test_stop_and_inhibit(self):
        cycle, telemetry, optical = self._running()
        self._publish(cycle, telemetry, optical, 40.0, 0.3, 4000)
        cycle.cycle(40.05)
        cycle.stop()
        stopped = cycle.cycle(40.15)
        self.assertEqual(stopped['mission']['state'], 'aborted')
        self.assertEqual(stopped['mission']['reason'], 'STOP')
        self.assertEqual(stopped['mission']['sink_duty'], 0.0)
        self.assertTrue(cycle.owner.stop_latch)
        self._publish(cycle, telemetry, optical, 40.2, 0.3, 4200)
        self.assertEqual(cycle.cycle(40.25)['mission']['state'], 'aborted')

        inhibited, inhibited_telemetry, inhibited_optical = self._running()
        self._publish(inhibited, inhibited_telemetry, inhibited_optical, 41.0, 0.3, 4100)
        inhibited.cycle(41.05)
        inhibited.owner._inhibit = True
        blocked = inhibited.cycle(41.15)
        self.assertEqual(blocked['mission']['reason'], 'INHIBIT')
        self.assertEqual(blocked['mission']['sink_duty'], 0.0)
        inhibited.owner._inhibit = False
        self._publish(inhibited, inhibited_telemetry, inhibited_optical, 41.2, 0.3, 4300)
        self.assertEqual(inhibited.cycle(41.25)['mission']['state'], 'aborted')
        self.assertEqual(cycle.backend.arm_calls, 0)
        self.assertEqual(cycle.backend.release_calls, 0)
        self.assertEqual(cycle.backend.reset_calls, 0)

    def test_brake_channels_stay_unknown(self):
        cycle, telemetry, optical = self._running(Diagnostics())
        self._publish(cycle, telemetry, optical, 50.0, 0.0, 5000)
        view = cycle.cycle(50.05)
        note = cycle.note_operator_observation('operator saw the pads')
        self.assertEqual(view['brake']['physical'], 'UNKNOWN')
        self.assertEqual(view['brake']['pwm_reported']['servo5_raw_us'], 999)
        self.assertEqual(view['brake']['pwm_reported']['servo6_raw_us'], 999)
        self.assertEqual(note['physical'], 'UNKNOWN')
        self.assertFalse(note['operator_observation_is_feedback'])
        self.assertEqual(note['operator_observation'], 'operator saw the pads')
        self.assertNotEqual(view['brake']['physical'], 'APPLIED')
        self.assertEqual(view['mission']['physical_stop'], 'UNKNOWN')
        self._publish(cycle, telemetry, optical, 50.1, 0.0, 5100)
        again = cycle.cycle(50.15)
        self.assertEqual(again['brake']['physical'], 'UNKNOWN')
        self.assertEqual(again['mission']['brake_state'], 'UNKNOWN')

    def test_physical_output_stays_blocked(self):
        owner, telemetry, optical = Owner(), Telemetry(), Optical()
        cycle = OwnerMission(owner, telemetry, optical, Diagnostics())
        cycle.configure(real_output=True, arm=True, release=True, tx=True, set_mode=True)
        with self.assertRaises(MissionRejected):
            cycle.prepare()
        with self.assertRaises(MissionRejected):
            cycle.arm()
        with self.assertRaises(MissionRejected):
            cycle.release()
        with self.assertRaises(MissionRejected):
            cycle.reset()
        with self.assertRaises(MissionRejected):
            cycle.set_mode('AUTO')
        with self.assertRaises(MissionRejected):
            cycle.enable_tx()
        self.assertFalse(cycle.real_output_enabled)
        with self.assertRaises(AttributeError):
            cycle.real_output_enabled = True
        self.assertEqual(optical.calls, [])
        self.assertEqual(telemetry.started, 0)
        self.assertEqual(cycle.backend.state.value, 'inactive')
        self.assertIs(type(cycle.backend.sink), MockMotionSink)

        live, live_telemetry, live_optical = self._running()
        live.backend.sink = object()
        with self.assertRaises(MissionRejected):
            live.cycle(60.0)
        self.assertIs(type(live.backend.sink), MockMotionSink)
        self.assertIs(type(live.backend.brakes), MockBrakeSink)
        live_optical.tx = True
        self._publish(live, live_telemetry, live_optical, 60.1, 0.0, 6000)
        blocked = live.cycle(60.15)
        self.assertEqual(blocked['mission']['state'], 'fault')
        self.assertEqual(live_optical.calls, [])
        self.assertEqual(live_optical.sent, 0)

    def test_reverse_stays_blocked_and_target_does_not_complete(self):
        cycle, telemetry, optical = self._running()
        stamp, boot, x = 70.0, 20000, 0.0
        for hold in (0.0, 0.0):
            self._publish(cycle, telemetry, optical, stamp, hold, boot)
            cycle.cycle(stamp + 0.05)
            stamp, boot = stamp + 0.1, boot + 100
        x = 0.08
        while x < 1.92 + 1e-9:
            self._publish(cycle, telemetry, optical, stamp, x, boot)
            cycle.cycle(stamp + 0.05)
            x = round(x + 0.08, 10)
            stamp, boot = stamp + 0.1, boot + 100
        status = None
        for hold in (1.96, 1.96):
            self._publish(cycle, telemetry, optical, stamp, hold, boot)
            status = cycle.cycle(stamp + 0.05)
            stamp, boot = stamp + 0.1, boot + 100
        self.assertEqual(list(cycle.backend.controller.waypoints), [0.0, 2.0, 0.0])
        self.assertEqual(status['mission']['reached'], [0.0, 2.0])
        self.assertEqual(status['mission']['reason'], 'REVERSE_BLOCKED_PENDING_ACCEPTANCE')
        self.assertFalse(status['mission']['reverse_admitted'])
        self.assertNotEqual(status['mission']['state'], 'completed')
        self.assertEqual(status['mission']['sink_duty'], 0.0)
        self.assertEqual(status['acceptance']['route'], 'HOME → TARGET 2 м')
        self.assertFalse(status['acceptance']['auto_return'])
        self.assertTrue(all(0.0 <= duty <= 0.02 for duty in cycle.backend.sink.writes))
        self.assertEqual(cycle.backend.arm_calls, 0)

    def test_no_actuator_or_reader_imports(self):
        tree = ast.parse((HERE / 'owner_mission.py').read_text(encoding='utf-8'))
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module.split('.')[0])
        for banned in (
            'serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio',
            'fcntl', 'termios', 'pixhawk_telemetry', 'cv2',
        ):
            self.assertNotIn(banned, imported)

    def _running(self, diagnostics=None):
        owner, telemetry, optical = Owner(), Telemetry(), Optical()
        cycle = OwnerMission(owner, telemetry, optical, diagnostics)
        cycle.prepare()
        cycle.start()
        return cycle, telemetry, optical

    def _publish(self, cycle, telemetry, optical, stamp, x, boot):
        optical.fresh = True
        optical.reason = 'VALID_POSE'
        optical.pose = frd(x, stamp)
        telemetry.put(stamp, boot)
        telemetry.beat(stamp)


if __name__ == '__main__':
    unittest.main()
