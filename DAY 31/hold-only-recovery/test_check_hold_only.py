import unittest

from check_hold_only import checks


class RecoveryReadiness(unittest.TestCase):
    def test_complete_readback_and_refusals(self):
        state = {'heartbeat_age_s': 0.2, 'pixhawk_mode': 4, 'pixhawk_disarmed': True}
        param = {'value': 1, 'age_s': 2}
        diagnostics = {'parameters': {'UGVB_APPLY_ONLY': param},
                       'brake_pwm': {'servo_state': 'FRESH', 'servo5_raw_us': 999,
                                     'servo6_raw_us': 999}}
        web = {'mode': 'INACTIVE', 'release_blocker': 'BRAKE_SERVICE_REQUIRED'}
        stop = {'stop_latch': True, 'reset_available': False, 'web_brake': web,
                'movement_allowed': False, 'brake_release': 'HOLD'}
        nav = {'tx_enabled': False, 'sent': 0}
        self.assertTrue(all(checks(state, diagnostics, stop, nav).values()))
        state['heartbeat_age_s'] = 4
        self.assertFalse(checks(state, diagnostics, stop, nav)['heartbeat_fresh'])
        web['permit'] = 'BENCH_RELEASE'
        self.assertFalse(checks(state, diagnostics, stop, nav)['no_active_release'])
        nav['tx_enabled'] = True
        self.assertFalse(checks(state, diagnostics, stop, nav)['externalnav_tx_off'])
        param['value'] = 0
        self.assertFalse(checks(state, diagnostics, stop, nav, operator_readback=1)['fc_apply_only'])
        diagnostics['parameters'].clear()
        self.assertFalse(checks(state, diagnostics, stop, nav)['fc_apply_only'])
        self.assertTrue(checks(state, diagnostics, stop, nav, operator_readback=1)['fc_apply_only'])


if __name__ == '__main__':
    unittest.main()
