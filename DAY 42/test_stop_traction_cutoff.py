"""Targeted STOP traction-cutoff tests. No SSH, ARM, RELEASE, or live TX."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / 'stop_traction_cutoff'))

from cutoff import DUTY_LIMIT, evaluate_cutoff, native_manual_conflict  # noqa: E402
from isolated_check import evaluate_isolated_check  # noqa: E402
from owner_cutoff import OwnerStopCutoff  # noqa: E402
from wire import CUTOFF, WIRE_NAME, decode_cutoff, pack_cutoff  # noqa: E402

LUA = HERE / 'stop_traction_cutoff' / 'ugv_stop_cutoff.lua'


def safe_ctx(**overrides):
    ctx = {
        'stop_latch': False,
        'gpio17_fresh': True,
        'gpio17_released': True,
        'inhibit': False,
        'disarmed': True,
        'hold': True,
        'mode': 4,
        'owner_fresh': True,
        'heartbeat_fresh': True,
        'lease_fresh': True,
        'fault': False,
        'brake_apply_command': True,
        'physical_cd_isolated': True,
        'steering': 0,
        'direction': 'HOLD',
        'duty': 0.0,
        'previous_cutoff': False,
        'explicit_reset': False,
        'auto_resume': False,
    }
    ctx.update(overrides)
    return ctx


class CutoffTests(unittest.TestCase):
    def test_duty_limit_constant(self):
        self.assertEqual(DUTY_LIMIT, 0.02)

    def test_stop_zeros_both_vesc(self):
        decision = evaluate_cutoff(safe_ctx(stop_latch=True, duty=0.02, direction='FORWARD'))
        self.assertTrue(decision['cutoff'])
        self.assertEqual(decision['left_vesc_duty'], 0.0)
        self.assertEqual(decision['right_vesc_duty'], 0.0)
        self.assertIn('STOP', decision['reasons'])
        self.assertFalse(decision['auto_resume'])

    def test_unknown_is_cutoff(self):
        decision = evaluate_cutoff({})
        self.assertTrue(decision['cutoff'])
        self.assertEqual(decision['duty'], 0.0)

    def test_native_manual_forces_hold_and_disarm(self):
        decision = evaluate_cutoff(safe_ctx(mode=0, hold=False, duty=0.02))
        self.assertTrue(decision['cutoff'])
        self.assertTrue(decision['request_hold'])
        self.assertTrue(decision['request_disarm'])
        self.assertIn('NATIVE_MANUAL_THROTTLE_PATH', decision['reasons'])
        self.assertFalse(decision['lua_manual_throttle_override'])

    def test_over_limit_duty_refused(self):
        decision = evaluate_cutoff(safe_ctx(duty=0.03, direction='FORWARD'))
        self.assertTrue(decision['cutoff'])
        self.assertEqual(decision['duty'], 0.0)
        self.assertIn('DUTY_LIMIT', decision['reasons'])

    def test_turn_forbidden(self):
        decision = evaluate_cutoff(safe_ctx(steering=0.2, direction='LEFT'))
        self.assertTrue(decision['cutoff'])
        self.assertIn('TURN_FORBIDDEN', decision['reasons'])

    def test_no_automatic_resume(self):
        decision = evaluate_cutoff(safe_ctx(previous_cutoff=True, explicit_reset=False))
        self.assertTrue(decision['cutoff'])
        self.assertIn('NO_AUTOMATIC_RESUME', decision['reasons'])

    def test_conflict_record(self):
        conflict = native_manual_conflict()
        self.assertFalse(conflict['brake_lua_intercepts_throttle'])
        self.assertFalse(conflict['lua_set_steering_and_throttle_overrides_manual'])
        self.assertFalse(conflict['gpio17_cuts_vesc_commands'])
        self.assertFalse(conflict['mot_thr_max_is_vesc_duty_limit'])

    def test_wire_round_trip(self):
        packet = pack_cutoff(CUTOFF, now_s=1.25)
        decoded = decode_cutoff(packet)
        self.assertEqual(decoded['name'], WIRE_NAME)
        self.assertEqual(decoded['value'], CUTOFF)
        self.assertEqual(decoded['sys'], 255)
        self.assertEqual(decoded['comp'], 190)

    def test_owner_default_does_not_live_tx(self):
        owner = OwnerStopCutoff(live_tx=False)
        result = owner.tick(None, safe_ctx(stop_latch=True))
        self.assertTrue(result['cutoff'])
        self.assertEqual(result['written'], 0)
        self.assertFalse(result['live_tx'])
        self.assertFalse(result['live_set_mode_sent'])
        self.assertFalse(result['live_disarm_sent'])
        with self.assertRaises(Exception):
            owner.reset()

    def test_lua_contract(self):
        text = LUA.read_text(encoding='utf-8')
        self.assertIn('vehicle:set_mode(HOLD)', text)
        self.assertIn('arming:disarm()', text)
        self.assertIn('UGVSTOPC1', text)
        self.assertNotIn('vehicle:set_steering_and_throttle(', text)
        self.assertNotIn('arming:arm', text)

    def test_isolated_check_blocked_without_admission(self):
        result = evaluate_isolated_check({}, {'disarmed': True, 'hold': True, 'stop_latch': True, 'inhibit': True, 'cd_isolated': True})
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['live_check'], 'NOT_RUN')
        self.assertEqual(result['live_motion'], 'BLOCKED')
        self.assertIn('SEPARATE_CUTOFF_CHECK_ADMISSION_REQUIRED', result['reasons'])


if __name__ == '__main__':
    unittest.main()
