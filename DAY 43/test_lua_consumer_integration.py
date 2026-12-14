"""Targeted DAY43 Lua consumer integration tests. No SSH, ARM, or live install."""
from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CANDIDATE = HERE / 'lua_consumer' / 'ugv_brake.lua'
ORIGINAL = HERE / 'lua_consumer' / 'backup' / 'ugv_brake.lua'
DAY42_ORIGINAL = HERE.parent / 'DAY 42' / 'stop_traction_cutoff' / 'ugv_brake.lua'
CONSUMER = HERE.parent / 'DAY 42' / 'first-motion' / 'ugv_auto_traction.lua'
INSTALLER = HERE.parent / 'DAY 30' / 'web-direct-lua-install.py'
PROCEDURE = HERE / 'LUA-CONSUMER-INSTALL-PROCEDURE.md'
ORIGINAL_SHA256 = 'fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8'

import sys
sys.path.insert(0, str(HERE / 'lua_consumer'))
from install_plan import REQUIRED_ADMISSIONS, evaluate_install_plan  # noqa: E402
from traction_arbiter import DUTY_LIMIT, arbitrate, clamp_command_duty  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def open_ctx(**overrides):
    ctx = {
        'cutoff_latched': False,
        'apply_only': 0,
        'service': 0,
        'armed': True,
        'mode': 15,
        'left_pwm': 1500,
        'right_pwm': 1500,
        'left_apply': 999,
        'right_apply': 999,
        'rc_valid': True,
        'rcmap_throttle': 3,
        'rc3_trim': 1500,
        'rc3_dz': 30,
        'ch3_pwm': 1500,
        'rc_options': 2,
        'inhibit': False,
        'brake_hold_only': False,
        'tx_off': True,
        'stop_latch': False,
        'milliduty': 200,
        'milliduty_age_ms': 10,
    }
    ctx.update(overrides)
    return ctx


class LuaConsumerIntegrationTests(unittest.TestCase):
    def test_original_backup_matches_live_attested_hash(self):
        self.assertEqual(sha256(ORIGINAL), ORIGINAL_SHA256)
        self.assertEqual(sha256(DAY42_ORIGINAL), ORIGINAL_SHA256)
        self.assertEqual(ORIGINAL.read_bytes(), DAY42_ORIGINAL.read_bytes())

    def test_candidate_is_single_autoload_and_keeps_brake_cutoff(self):
        text = CANDIDATE.read_text(encoding='utf-8')
        original = ORIGINAL.read_text(encoding='utf-8')
        self.assertIn('single autoload /APM/scripts/ugv_brake.lua', text)
        self.assertIn('UGVBRAKE03', text)
        self.assertIn('UGVWEBBR01', text)
        self.assertIn('UGVBENCH01', text)
        self.assertIn('UGVSTOPC1', text)
        self.assertIn('vehicle:set_mode(STOP_HOLD_MODE)', text)
        self.assertIn('arming:disarm()', text)
        self.assertIn('set_output_pwm(94', text)
        self.assertIn('set_output_pwm(95', text)
        self.assertIn('cutoff_latched', text)
        self.assertNotIn('arming:arm', text)
        self.assertNotIn('PARAM_SET', text)
        for needle in (
            'UGVB_APPLY_ONLY',
            'UGVB_SERVICE',
            'RESET_RELEASE',
            'web_window = 15000',
            'Disable MAVLink RC overrides for trusted CH8',
        ):
            self.assertIn(needle, original)
            self.assertIn(needle, text)

    def test_candidate_integrates_consumer_without_second_script(self):
        text = CANDIDATE.read_text(encoding='utf-8')
        consumer = CONSUMER.read_text(encoding='utf-8')
        self.assertIn('UGVTRACTN1', consumer)
        self.assertIn('UGVTRACTN1', text)
        self.assertIn('DUTY_LIMIT = 0.02', text)
        self.assertIn('MAX_MILLI = 200', text)
        self.assertIn('vehicle:set_steering_and_throttle(0, duty)', text)
        self.assertIn('command_guided_throttle(0)', text)
        self.assertIn('observe_traction', text)
        self.assertNotIn('ugv_auto_traction.lua', text)

    def test_command_clamp_is_not_hardware_guarantee(self):
        self.assertEqual(DUTY_LIMIT, 0.02)
        self.assertEqual(clamp_command_duty(200), 0.02)
        self.assertEqual(clamp_command_duty(-200), -0.02)
        self.assertEqual(clamp_command_duty(201), 0.0)
        self.assertEqual(clamp_command_duty(-201), 0.0)
        result = arbitrate(open_ctx())
        self.assertEqual(result['duty'], 0.02)
        self.assertFalse(result['hardware_duty_guarantee'])
        self.assertEqual(result['command_clamp'], 0.02)

    def test_blocked_until_arm_release_and_protections(self):
        for field, value in (
            ('cutoff_latched', True),
            ('apply_only', 1),
            ('armed', False),
            ('mode', 4),
            ('mode', 0),
            ('left_pwm', 999),
            ('right_pwm', 999),
            ('inhibit', True),
            ('brake_hold_only', True),
            ('tx_off', False),
            ('stop_latch', True),
            ('ch3_pwm', 1700),
        ):
            result = arbitrate(open_ctx(**{field: value}))
            self.assertEqual(result['duty'], 0.0, field)
            self.assertEqual(result['source'], 'NONE', field)
            self.assertFalse(result['elrs_command'])
            self.assertEqual(result['owner_web_traction'], 0.0)
            self.assertFalse(result['auto_resume'])

    def test_elrs_owner_auto_do_not_command_together(self):
        conflict = arbitrate(open_ctx(ch3_pwm=1800, milliduty=200))
        self.assertEqual(conflict['duty'], 0.0)
        web = arbitrate(open_ctx(milliduty=0))
        self.assertEqual(web['duty'], 0.0)
        auto = arbitrate(open_ctx(milliduty=150))
        self.assertEqual(auto['duty'], 0.015)
        self.assertEqual(auto['source'], 'UGVTRACTN1')
        stale = arbitrate(open_ctx(milliduty_age_ms=350))
        self.assertEqual(stale['duty'], 0.0)

    def test_installer_writes_only_ugv_brake_and_no_param_set(self):
        text = INSTALLER.read_text(encoding='utf-8')
        self.assertIn("ACTIVE = '/APM/scripts/ugv_brake.lua'", text)
        self.assertNotIn('param_set_send', text)
        self.assertNotIn('PARAM_SET', text)
        self.assertIn('param_request_read_send', text)

    def test_install_plan_blocked_without_separate_admission(self):
        result = evaluate_install_plan({}, {'hold': True, 'disarmed': True, 'stop_latch': True})
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(result['live_install'], 'NOT_RUN')
        self.assertEqual(result['fc_live_backup'], 'NOT_RUN')
        self.assertEqual(result['autoload_lua'], '/APM/scripts/ugv_brake.lua')
        self.assertIn('/APM/scripts/ugv_auto_traction.lua', result['forbidden_second_autoload'])
        self.assertFalse(result['param_set'])
        self.assertEqual(result['traction_after_install'], 'DISABLED')
        self.assertEqual(result['live_motion'], 'BLOCKED')

    def test_install_plan_blocked_even_with_admission_on_rover_4_7_2(self):
        snapshot = {'hold': True, 'disarmed': True, 'stop_latch': True,
                    'apply_only': True, 'service': 0}
        plan = evaluate_install_plan(dict.fromkeys(REQUIRED_ADMISSIONS, True), snapshot)
        self.assertEqual(plan['status'], 'BLOCKED')
        self.assertEqual(plan['reasons'], ['OWNER_CONSUMER_TRACTION_AUTHORITY_UNAVAILABLE'])

    def test_procedure_forbids_live_install_now(self):
        text = PROCEDURE.read_text(encoding='utf-8')
        self.assertIn('Live install зараз NOT RUN', text)
        self.assertIn('лише `/APM/scripts/ugv_brake.lua`', text)
        self.assertIn('PARAM_SET не виконується', text)
        self.assertIn('Другий autoload заборонений', text)
        self.assertIn('FC live backup NOT RUN', text)
        self.assertIn(ORIGINAL_SHA256, text)


if __name__ == '__main__':
    unittest.main()
