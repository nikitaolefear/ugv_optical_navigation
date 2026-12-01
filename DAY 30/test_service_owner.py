"""Offline tests, imported against an owner copy with owner.patch applied."""
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from pymavlink.dialects.v20 import ardupilotmega as mav

from disarm_control.engine import Rejected
from production_stop.bench_brake_link import BenchBrakeLink
from production_stop.owner_bridge import OwnerProductionStop
from stop_latch_test.hold_runner import parse_args


class BenchCycleTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.pwm = 999
        self.inhibit = True
        self.throttle = 1500
        self.armed = False
        self.rc_ok = True
        self.packets = []
        self.reader = SimpleNamespace(lock=RLock(), clock=lambda: self.now, heartbeat_safety_serial=0)
        self.disarm = Mock()
        self.disarm._heartbeat.side_effect = lambda now: (
            now, SimpleNamespace(base_mode=128 if self.armed else 0), (1, 1), 1, 0)
        self.stop = Mock(storage_fault=False, committed_latch=True)
        self.stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
        self.stop.bench.disarm_pending.return_value = False
        self.link = BenchBrakeLink(
            self.reader, self.disarm, self.stop, mav.MAVLink(None, 255, 190),
            lambda: {'at': self.now, 'channels': {'3': self.throttle, '8': self.pwm}},
            parameters=lambda: {key: {'value': value} for key, value in {
                'UGVB_SERVICE': 1, 'UGVB_APPLY_ONLY': 0, 'RCMAP_THROTTLE': 3,
                'UGVB_CH_APPLY': 999, 'UGVB_CH_RELEASE': 2000, 'RC8_OPTION': 0,
                'RC3_TRIM': 1500, 'RC3_DZ': 30, 'RC_OPTIONS': 2, 'MODE_CH': 0,
            }.items()},
            inhibited=lambda: self.inhibit, write=self.write,
            rc_health=lambda: dict(at=self.now, present=65536, enabled=65536,
                                   health=65536 if self.rc_ok else 0))

    def write(self, fd, raw):
        self.assertIsNone(fd)
        packet, = mav.MAVLink(None).parse_buffer(raw)
        self.assertEqual(packet.name, self.link.wire_name.decode())
        self.packets.append(packet.value)
        return len(raw)

    def tick(self, elapsed=.11, *, refresh_front=True):
        self.now += elapsed
        if refresh_front:
            self.link.observe_front('RELEASED', self.now)
        self.link.tick(None)

    def release(self):
        self.tick()
        self.assertEqual(self.packets[-1], 0)
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.packets[-1], 2)

    def test_startup_waits_for_first_heartbeat_with_no_release(self):
        heartbeat = self.disarm._heartbeat.side_effect
        self.disarm._heartbeat.side_effect = Rejected('initial heartbeat unavailable')
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(self.packets, [])
        self.disarm._heartbeat.side_effect = heartbeat
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(self.packets, [0])
        self.pwm = 999
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_READY')
        self.disarm._heartbeat.side_effect = Rejected('heartbeat lost after ready')
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_FINISHED')
        self.disarm._heartbeat.side_effect = heartbeat
        self.pwm = 2000
        self.tick()
        self.assertNotIn(2, self.packets)

    def test_startup_heartbeat_wait_expires_at_setup_deadline(self):
        heartbeat = self.disarm._heartbeat.side_effect
        self.disarm._heartbeat.side_effect = Rejected('initial heartbeat unavailable')
        self.tick(self.link.setup_s)
        self.assertEqual(self.link.fault_reason, 'BENCH_WINDOW_EXPIRED')
        self.disarm._heartbeat.side_effect = heartbeat
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_FINISHED')
        self.assertEqual(self.packets, [0])

    def start_direct_web(self):
        self.link.web_direct = True
        self.link.wire_name = b'UGVWEBBR01'
        original = self.link.parameters
        self.link.parameters = lambda: dict(original(), UGVB_SERVICE={'value': 2})
        self.pwm = 0  # No usable CH8 input.
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_READY')
        self.assertEqual(self.packets, [0])
        self.assertIsNone(self.link.web_release_blocker(self.now))
        return '2460c5a8-e58c-4ca3-b824-894b68ac5c00'

    def test_direct_web_apply_and_session_grant(self):
        request = self.start_direct_web()
        self.assertFalse(self.link.keep_web_release(request, 11, self.now))
        self.link.accept_web_release(request, 11)
        self.assertFalse(self.link.keep_web_release(request, 12, self.now))
        self.assertFalse(self.link.keep_web_release('another-grant', 11, self.now))
        self.tick()
        self.assertEqual(self.packets, [0, 2])
        self.assertTrue(self.link.keep_web_release(request, 11, self.now))
        self.tick()
        self.assertEqual(self.packets[-1], 1)
        self.link.cancel_service('BENCH_STOP')
        self.tick()
        self.assertEqual(self.packets[-1], 0)
        self.assertFalse(self.link.keep_web_release(request, 11, self.now))
        self.assertEqual(self.link.web_release_blocker(self.now), 'BRAKE_RELEASE_ALREADY_REQUESTED')

    def test_direct_web_grant_expires_without_session_and_does_not_recover(self):
        request = self.start_direct_web()
        self.link.accept_web_release(request, 11)
        for _ in range(4):
            self.tick(.10)
        self.assertEqual(self.link.fault_reason, 'BENCH_WEB_LEASE_LOST')
        self.assertFalse(self.link.keep_web_release(request, 11, self.now))
        self.tick()
        self.assertEqual(self.packets[-1], 0)
        self.assertEqual(self.packets.count(2), 1)

    def test_direct_web_keep_does_not_extend_absolute_window(self):
        request = self.start_direct_web()
        self.link.accept_web_release(request, 11)
        while self.now + .101 < self.link.release_deadline:
            self.tick(.10)
            self.assertTrue(self.link.keep_web_release(request, 11, self.now))
        self.tick(.15)
        self.assertEqual(self.link.fault_reason, 'BENCH_WINDOW_EXPIRED')
        self.assertEqual(self.packets[-1], 0)

    def test_direct_web_loss_of_rc_at_apply_keeps_gate_closed(self):
        request = self.start_direct_web()
        self.link.accept_web_release(request, 11)
        self.rc_ok = False
        self.tick()
        self.assertEqual(self.packets, [0, 0])
        self.assertEqual(self.link.phase, 'BENCH_FINISHED')

    def test_requires_manual_apply_before_release(self):
        self.pwm = 2000
        self.tick()
        self.tick()
        self.assertEqual(self.packets, [0, 0])
        self.pwm = 999
        self.release()
        self.tick()
        self.assertEqual(self.packets[-1], 1)
        self.assertFalse(self.link.traction_ready())
        self.assertEqual(self.link.reset_blocker(self.now), 'BRAKE_HOLD_ONLY')

    def test_stop_edge_between_ticks_is_sticky(self):
        self.release()
        self.link.observe_front('PRESSED', self.now + .02)
        self.link.observe_front('RELEASED', self.now + .03)
        self.tick()
        self.assertEqual(self.packets[-1], 0)
        self.assertEqual(self.link.fault_reason, 'BENCH_GPIO_STOP')
        self.pwm = 999
        self.tick()
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.packets.count(2), 1)

    def test_deadline_is_not_extended_by_keep(self):
        self.release()
        for _ in range(26):
            self.tick()
        self.assertEqual(self.packets[-1], 1)
        self.link.observe_front('PRESSED', self.link.release_deadline + .001)
        self.tick(.11)
        self.assertEqual(self.packets[-1], 0)
        self.assertEqual(self.link.fault_reason, 'BENCH_WINDOW_EXPIRED')

    def test_heartbeat_loss_stops_keep_and_recovery_stays_hold(self):
        self.release()
        self.disarm._heartbeat.side_effect = Rejected('simulated disconnect')
        self.tick()
        self.assertEqual(self.packets, [0, 2])
        self.disarm._heartbeat.side_effect = None
        self.disarm._heartbeat.return_value = (0, SimpleNamespace(base_mode=0), (1, 1), 1, 0)
        self.tick()
        self.assertEqual(self.packets, [0, 2, 0])

    def test_stale_gpio_and_inhibit_cancel(self):
        self.release()
        self.tick(.51, refresh_front=False)
        self.assertEqual(self.packets[-1], 0)
        self.setUp()
        self.release()
        self.inhibit = False
        self.tick()
        self.assertEqual(self.packets[-1], 0)

    def test_rc_loss_with_retained_release_pwm(self):
        self.release()
        self.rc_ok = False
        self.tick()
        self.rc_ok = True
        self.tick()
        self.assertEqual(self.packets, [0, 2, 0, 0])
        self.assertEqual(self.link.phase, 'BENCH_FINISHED')

    def test_owner_lease_expires_before_renewal(self):
        self.release()
        self.tick(.351)
        self.tick()
        self.assertEqual(self.packets, [0, 2, 0, 0])
        self.assertEqual(self.link.fault_reason, 'BRAKE_OWNER_LEASE_LOST')

    def test_throttle_and_heartbeat_epoch_cancel(self):
        self.release()
        self.throttle = 1600
        self.tick()
        self.assertEqual(self.link.fault_reason, 'BRAKE_THROTTLE_NOT_NEUTRAL')
        self.setUp()
        self.release()
        self.reader.heartbeat_safety_serial += 1
        self.tick()
        self.assertEqual(self.link.fault_reason, 'BRAKE_OWNER_LEASE_LOST')

    def test_rejects_web_release_in_ch8_profile(self):
        self.tick()
        self.assertEqual(self.link.web_release_blocker(self.now), 'BRAKE_SERVICE_CH8_ONLY')

    def test_web_profile_requires_a_new_request_and_ch8_confirmation(self):
        self.link.web_confirm = True
        self.tick()
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.packets, [0, 0])
        self.assertEqual(self.link.fault_reason, 'BENCH_WEB_CONFIRM_REQUIRED')

    def test_web_owner_path_keeps_traction_latched_and_apply_wins(self):
        with TemporaryDirectory() as root:
            owner = OwnerProductionStop(self.reader, self.stop.bench, Path(root) / 'stop.db')
            self.link.stop = owner
            owner.brake = self.link
            self.link.web_confirm = True
            self.tick()
            request_id = '11111111-1111-1111-1111-111111111111'
            release = owner.web_brake('BRAKE_RELEASE', 1, 'operator', request_id)
            self.assertEqual(release['state'], 'REQUESTED')
            self.assertEqual(owner.journal.db.execute('SELECT latched FROM stop_state').fetchone(), (1,))
            self.tick()
            self.assertNotIn(2, self.packets)
            self.pwm = 2000
            self.tick()
            self.assertEqual(self.packets[-1], 2)
            self.assertFalse(owner.traction_readiness()['ready'])
            owner.web_brake('BRAKE_APPLY', 1, 'operator', request_id)
            self.tick()
            self.assertEqual(self.packets[-1], 0)
            self.assertEqual(self.link.phase, 'BENCH_FINISHED')
            owner.close()

    def test_web_confirmation_expires(self):
        self.link.web_confirm = True
        self.tick()
        self.link.accept_web_release('test')
        for _ in range(28):
            self.tick()
        self.pwm = 2000
        self.tick()
        self.assertNotIn(2, self.packets)

    def test_cli_requires_hold_only_and_observe_only(self):
        args = ['--journal', 'unused', '--web-disarm-socket', 'unused', '--web-disarm-db', 'unused',
                '--web-disarm-client-uid', '999', '--web-disarm-client-gid', '983',
                '--functional-brake-boot-id', 'boot', '--brake-hold-only',
                '--externalnav-observe-only', '--observe-brake-pwm',
                '--isolated-brake-cycle', 'VESC_ISOLATED_OPERATOR_PRESENT']
        self.assertTrue(parse_args(args).isolated_brake_cycle)
        for invalid in ([s for s in args if s != '--brake-hold-only'],
                        args + ['--web-arm-boot-id', 'boot'],
                        [s.replace('--externalnav-observe-only', '--externalnav-tx') for s in args]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                parse_args(invalid)


if __name__ == '__main__':
    unittest.main(verbosity=2)
