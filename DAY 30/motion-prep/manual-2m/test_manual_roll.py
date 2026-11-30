"""Manual-roll window: every DAY 30 service cancellation path still applies."""
from contextlib import redirect_stderr
from io import StringIO
import unittest

from pymavlink.dialects.v20 import ardupilotmega as mav

from production_stop.bench_brake_link import BenchBrakeLink
from stop_latch_test.hold_runner import parse_args
import test_service_owner as day30


class ManualRollTests(day30.BenchCycleTests):
    def setUp(self):
        super().setUp()
        link = self.link
        self.link = BenchBrakeLink(
            self.reader, self.disarm, self.stop, mav.MAVLink(None, 255, 190), link.rc_snapshot,
            parameters=link.parameters, inhibited=link.inhibited, write=self.write,
            rc_health=link.rc_health, manual_roll=True)

    # The WEB confirmation profile is not available in manual roll.
    test_web_profile_requires_a_new_request_and_ch8_confirmation = None
    test_web_owner_path_keeps_traction_latched_and_apply_wins = None
    test_web_confirmation_expires = None

    def test_release_holds_for_the_roll_and_ends_at_sixty_seconds(self):
        self.release()
        while self.now < self.link.release_deadline - .2:
            self.tick()
        self.assertEqual(self.packets[-1], 1)
        self.assertEqual(self.link.phase, 'BENCH_RELEASE')
        self.tick(.3)
        self.assertEqual(self.packets[-1], 0)
        self.assertEqual(self.link.fault_reason, 'BENCH_WINDOW_EXPIRED')
        self.pwm = 999
        self.tick()
        self.pwm = 2000
        self.tick()
        self.assertEqual(self.packets.count(2), 1)

    def test_ch8_back_to_apply_mid_roll(self):
        self.release()
        for _ in range(100):
            self.tick()
        self.pwm = 999
        self.tick()
        self.assertEqual(self.packets[-1], 0)
        self.assertEqual(self.link.fault_reason, 'BENCH_CH8_LEFT_RELEASE')

    def test_manual_roll_is_ch8_only(self):
        with self.assertRaises(ValueError):
            BenchBrakeLink(self.reader, self.disarm, self.stop, mav.MAVLink(None, 255, 190),
                           self.link.rc_snapshot, inhibited=lambda: True, web_confirm=True, manual_roll=True)

    def test_cli_manual_roll_leaves_camera_to_the_validator(self):
        args = ['--journal', 'unused', '--web-disarm-socket', 'unused', '--web-disarm-db', 'unused',
                '--web-disarm-client-uid', '999', '--web-disarm-client-gid', '983',
                '--functional-brake-boot-id', 'boot', '--brake-hold-only', '--observe-brake-pwm',
                '--isolated-brake-cycle', 'VESC_ISOLATED_MANUAL_ROLL']
        parsed = parse_args(args)
        self.assertEqual(parsed.isolated_brake_cycle, 'VESC_ISOLATED_MANUAL_ROLL')
        self.assertFalse(parsed.externalnav_observe_only)
        for extra in (['--externalnav-tx'], ['--externalnav-observe-only']):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                parse_args(args + extra)


del day30.BenchCycleTests

if __name__ == '__main__':
    unittest.main(verbosity=2)
