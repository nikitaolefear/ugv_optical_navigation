"""Targeted tests for DAY41 real traction transport and HOME→2 m→HOME integration.

Does not re-run Stage B, WEB MANUAL, MAVFTP, or SD inventory. Does not open
serial, ARM, RELEASE, or treat MockMotionSink as hardware."""
from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'DAY 41' / 'real-traction'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'prep'))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))

from linear_controller import PoseSample, VESC_DUTY_LIMIT  # noqa: E402
from linear_traction_mission import (  # noqa: E402
    ROUTE,
    LinearTractionMission,
    admitted_ctx,
    unlocked_locks,
)
from motion_gate import LockSnapshot  # noqa: E402
from owner_traction_transport import (  # noqa: E402
    MAX_MILLI,
    NAMED_VALUE_INT_ID,
    OWNER_COMP,
    OWNER_SYS,
    WIRE_NAME,
    OwnerTractionTransport,
    TractionRefused,
    decode_named_value_int,
    milliduty,
    pack_milliduty,
)


HERE = Path(__file__).resolve().parent
LUA_SCRIPT = HERE / 'real-traction' / 'ugv_auto_traction.lua'
LUA_COMMAND = HERE / 'real-traction' / 'auto_traction_command.lua'
MISSION_JSON = HERE / 'real-traction' / 'mission_package.json'
TRANSPORT_PY = HERE / 'real-traction' / 'owner_traction_transport.py'
MISSION_PY = HERE / 'real-traction' / 'linear_traction_mission.py'


def _fd():
    return io.BytesIO()


def _wire(packet: bytes) -> dict:
    decoded = decode_named_value_int(packet)
    decoded['name'] = decoded['name'] if isinstance(decoded['name'], bytes) else str(decoded['name']).encode()
    return decoded


class Milliduty(unittest.TestCase):
    def test_limit_unchanged(self):
        self.assertEqual(VESC_DUTY_LIMIT, 0.02)
        self.assertEqual(MAX_MILLI, 200)
        self.assertEqual(milliduty(0.02), 200)
        self.assertEqual(milliduty(-0.02), -200)
        self.assertEqual(milliduty(0.0), 0)

    def test_over_limit_refused(self):
        with self.assertRaises(TractionRefused) as raised:
            milliduty(0.03)
        self.assertEqual(str(raised.exception), 'DUTY_LIMIT')
        with self.assertRaises(TractionRefused):
            milliduty(-0.0201)


class OwnerWire(unittest.TestCase):
    def test_pack_uses_existing_owner_named_value_int(self):
        packet = pack_milliduty(200, now_s=1.5)
        decoded = _wire(packet)
        self.assertEqual(decoded['sys'], OWNER_SYS)
        self.assertEqual(decoded['comp'], OWNER_COMP)
        self.assertEqual(decoded['msgid'], NAMED_VALUE_INT_ID)
        self.assertEqual(decoded['type'], 'NAMED_VALUE_INT')
        self.assertEqual(decoded['name'].rstrip(b'\x00'), WIRE_NAME)
        self.assertEqual(decoded['value'], 200)
        self.assertGreater(len(packet), 0)
        from pymavlink.dialects.v20 import ardupilotmega as mav
        parsed = mav.MAVLink(None).parse_buffer(packet)[0]
        self.assertEqual(parsed.get_type(), 'NAMED_VALUE_INT')
        self.assertEqual(parsed.get_srcSystem(), 255)
        self.assertEqual(parsed.get_srcComponent(), 190)
        self.assertEqual(int(parsed.value), 200)

    def test_publish_writes_real_frame_not_mock(self):
        transport = OwnerTractionTransport()
        fd = _fd()
        result = transport.publish(fd, 0.02, admitted_ctx())
        self.assertTrue(result['written'])
        self.assertGreater(result['bytes'], 0)
        self.assertFalse(result['mock'])
        self.assertEqual(result['milliduty'], 200)
        self.assertEqual(result['sys'], 255)
        self.assertEqual(result['comp'], 190)
        self.assertEqual(fd.getvalue(), result['packet'])
        self.assertEqual(_wire(result['packet'])['value'], 200)

    def test_missing_fd_is_not_a_write(self):
        result = OwnerTractionTransport().publish(None, 0.02, admitted_ctx())
        self.assertFalse(result['written'])
        self.assertEqual(result['bytes'], 0)
        self.assertEqual(result['reason'], 'NO_OWNER_FD')

    def test_stop_zeros_and_refuses_resume(self):
        transport = OwnerTractionTransport()
        fd = _fd()
        first = transport.publish(fd, 0.02, admitted_ctx())
        self.assertEqual(first['milliduty'], 200)
        fd = _fd()
        stopped = transport.publish(fd, 0.02, admitted_ctx(stop=True))
        self.assertEqual(stopped['milliduty'], 0)
        self.assertIn('STOP', stopped['blocks'])
        fd = _fd()
        again = transport.publish(fd, 0.02, admitted_ctx(stop=False))
        self.assertEqual(again['milliduty'], 0)
        self.assertTrue(transport.stop_latched)
        self.assertFalse(again.get('auto_resume'))

    def test_telemetry_permission_and_brake_loss_zero_traction(self):
        transport = OwnerTractionTransport()
        for extra in (
            {'heartbeat_fresh': False},
            {'telemetry_fresh': False},
            {'movement_permission': False},
            {'brake_physical': 'UNKNOWN'},
            {'brake_observation': 'PWM'},
            {'pwm_is_proof': True},
        ):
            fd = _fd()
            result = transport.publish(fd, 0.02, admitted_ctx(**extra))
            self.assertEqual(result['milliduty'], 0, extra)
            self.assertTrue(result['written'], extra)
            self.assertEqual(_wire(result['packet'])['value'], 0)

    def test_reverse_without_stop_is_zero(self):
        fd = _fd()
        result = OwnerTractionTransport().publish(
            fd, -0.02, admitted_ctx(direction='REVERSE', stop_confirmed=False))
        self.assertEqual(result['milliduty'], 0)
        self.assertIn('WAIT_STOP_BEFORE_REVERSAL', result['blocks'])

    def test_reverse_after_stop_writes_negative_milliduty(self):
        fd = _fd()
        result = OwnerTractionTransport().publish(
            fd, -0.02, admitted_ctx(direction='REVERSE', stop_confirmed=True))
        self.assertEqual(result['milliduty'], -200)
        self.assertEqual(_wire(result['packet'])['value'], -200)

    def test_steering_rejected(self):
        fd = _fd()
        result = OwnerTractionTransport().publish(fd, 0.02, admitted_ctx(steering=0.1))
        self.assertEqual(result['milliduty'], 0)
        self.assertIn('TURN_FORBIDDEN', result['blocks'])


class LuaContract(unittest.TestCase):
    def test_script_uses_existing_owner_wire_and_rover_throttle(self):
        script = LUA_SCRIPT.read_text(encoding='utf-8')
        command = LUA_COMMAND.read_text(encoding='utf-8')
        self.assertIn('UGVTRACTN1', script)
        self.assertIn('register_rx_msgid(252)', script)
        self.assertIn('sys ~= 255', script)
        self.assertIn('comp ~= 190', script)
        self.assertIn('UGVB_LINK', script)
        self.assertIn('vehicle:set_steering_and_throttle(0, duty)', script)
        self.assertIn('DUTY_LIMIT = 0.02', script)
        self.assertIn('MAX_MILLI = 200', script)
        self.assertIn('lease = 50, 350', script)
        self.assertNotIn('register_rx_msgid(70)', script)
        self.assertNotIn('set_output_pwm', script)
        self.assertNotIn('arming:arm', script)
        self.assertIn('source = "AUTO"', command)
        self.assertIn('DUTY_LIMIT = 0.02', command)
        self.assertNotIn('SRV_Channels', command)

    def test_python_does_not_invent_override_or_can(self):
        text = TRANSPORT_PY.read_text(encoding='utf-8') + MISSION_PY.read_text(encoding='utf-8')
        self.assertIn('NAMED_VALUE_INT_ID = 252', text)
        self.assertNotIn('msgid = 70', text)
        self.assertNotIn('COMMAND_LONG', text)
        self.assertNotIn('/dev/tty', text)
        self.assertNotIn('MockMotionSink', text)


class Home2mMission(unittest.TestCase):
    def setUp(self):
        self.mission = LinearTractionMission()
        self.locks = unlocked_locks()
        self.fd = _fd()

    def _tick(self, s, speed, **ctx):
        pose = PoseSample(s_m=s, yaw_rad=0.0, speed_m_s=speed, fresh=True)
        return self.mission.tick(pose, self.locks, admitted_ctx(**ctx), self.fd)

    def test_package_route_is_home_2m_home(self):
        package = json.loads(MISSION_JSON.read_text(encoding='utf-8'))
        self.assertEqual(package['route_m'], [0.0, 2.0, 0.0])
        self.assertEqual(package['duty_limit'], 0.02)
        self.assertFalse(package['turns'])
        self.assertEqual(ROUTE, [0.0, 2.0, 0.0])
        self.assertEqual(package['owner_wire']['sys'], 255)
        self.assertEqual(package['owner_wire']['comp'], 190)
        self.assertEqual(package['owner_wire']['msgid'], 252)

    def test_forward_writes_positive_milliduty(self):
        view = self._tick(0.0, 0.0)
        self.assertEqual(view['waypoints'], [0.0, 2.0, 0.0])
        self.assertEqual(view['steering'], 0.0)
        self.assertFalse(view['mock'])
        self.assertEqual(view['milliduty'], 200)
        self.assertTrue(view['written'])
        self.assertEqual(_wire(view['packet'])['value'], 200)
        self.assertEqual(view['direction'], 'FORWARD')

    def test_moving_toward_2m_does_not_reverse(self):
        home = self._tick(0.0, 0.0)
        self.assertEqual(home['direction'], 'FORWARD')
        view = self._tick(1.0, 0.1)
        self.assertGreater(view['milliduty'], 0)
        self.assertLessEqual(abs(view['duty']), 0.02)

    def test_reverse_blocked_until_full_stop(self):
        self._tick(0.0, 0.0)
        view = self._tick(1.96, 0.05)
        self.assertGreaterEqual(view['milliduty'], 0)
        self.assertNotEqual(view['phase'], 'reverse')

    def test_home_2m_stop_home_writes_forward_then_reverse(self):
        self._tick(0.0, 0.0)
        forward = self._tick(0.2, 0.1)
        self.assertEqual(forward['milliduty'], 200)
        stopped = self._tick(1.96, 0.0)
        self.assertEqual(stopped['phase'], 'reverse')
        self.assertEqual(stopped['milliduty'], -200)
        self.assertEqual(_wire(stopped['packet'])['value'], -200)
        rolling = self._tick(1.0, 0.1)
        self.assertEqual(rolling['phase'], 'reverse')
        self.assertLess(rolling['milliduty'], 0)
        done = self._tick(0.02, 0.0)
        self.assertEqual(done['phase'], 'complete')
        self.assertEqual(done['milliduty'], 0)
        self.assertEqual(done['reason'], 'MISSION_COMPLETE')
        self.assertFalse(done['auto_resume'])

    def test_stop_has_priority_and_does_not_resume(self):
        self._tick(0.0, 0.0)
        self._tick(0.2, 0.1)
        pose = PoseSample(s_m=0.4, yaw_rad=0.0, speed_m_s=0.1, fresh=True)
        stopped = self.mission.tick(pose, self.locks, admitted_ctx(stop=True), self.fd)
        self.assertEqual(stopped['milliduty'], 0)
        self.assertEqual(stopped['reason'], 'STOP')
        with self.assertRaises(TractionRefused):
            self.mission.start()
        resumed = self.mission.tick(pose, self.locks, admitted_ctx(stop=False), self.fd)
        self.assertEqual(resumed['milliduty'], 0)
        self.assertFalse(resumed['auto_resume'])

    def test_existing_motion_gate_still_zeros(self):
        self._tick(0.0, 0.0)
        self._tick(0.2, 0.1)
        pose = PoseSample(s_m=0.4, yaw_rad=0.0, speed_m_s=0.1, fresh=True)
        locked = LockSnapshot(
            stop_latch=True,
            movement_allowed=True,
            tx_enabled=False,
            armed=False,
            release_active=False,
            hardware_repair_confirmed=True,
        )
        view = self.mission.tick(pose, locked, admitted_ctx(), self.fd)
        self.assertEqual(view['milliduty'], 0)
        self.assertEqual(view['reason'], 'STOP')

    def test_loss_of_heartbeat_or_permission_halts(self):
        self._tick(0.0, 0.0)
        self._tick(0.2, 0.1)
        pose = PoseSample(s_m=0.4, yaw_rad=0.0, speed_m_s=0.1, fresh=True)
        lost = self.mission.tick(
            pose, self.locks, admitted_ctx(heartbeat_fresh=False), self.fd)
        self.assertEqual(lost['milliduty'], 0)
        self.assertEqual(lost['reason'], 'STALE_HEARTBEAT')
        later = self.mission.tick(pose, self.locks, admitted_ctx(), self.fd)
        self.assertEqual(later['milliduty'], 0)

    def test_brake_unconfirmed_blocks(self):
        pose = PoseSample(s_m=0.0, yaw_rad=0.0, speed_m_s=0.0, fresh=True)
        view = self.mission.tick(
            pose, self.locks, admitted_ctx(brake_physical='UNKNOWN'), self.fd)
        self.assertEqual(view['milliduty'], 0)
        self.assertEqual(view['reason'], 'BRAKE_UNCONFIRMED')


if __name__ == '__main__':
    unittest.main()
