"""Regression tests for FC uptime reboot detection."""
import unittest

from fc_boot_guard import note_boot_ms, safety_actions_on_reboot


class FcBootGuard(unittest.TestCase):
    def test_first_sample_does_not_trip(self):
        state = {}
        self.assertFalse(note_boot_ms(state, 1000))
        self.assertEqual(state['last_fc_boot_ms'], 1000)

    def test_monotonic_increase_ok(self):
        state = {'last_fc_boot_ms': 1000}
        self.assertFalse(note_boot_ms(state, 1500))
        self.assertEqual(state['last_fc_boot_ms'], 1500)

    def test_regression_same_owner_pid_scenario(self):
        """Day 31 class: PID unchanged, time_boot_ms restarts near zero."""
        state = {'last_fc_boot_ms': 1_487_656}
        self.assertTrue(note_boot_ms(state, 500))
        self.assertEqual(state['last_fc_boot_ms'], 500)

    def test_invalid_boot_ignored(self):
        state = {'last_fc_boot_ms': 10}
        self.assertFalse(note_boot_ms(state, None))
        self.assertFalse(note_boot_ms(state, -1))
        self.assertEqual(state['last_fc_boot_ms'], 10)

    def test_safety_actions_forbid_auto_control(self):
        actions = safety_actions_on_reboot()
        self.assertTrue(actions['bump_heartbeat_safety_serial'])
        self.assertTrue(actions['call_owner_lost'])
        self.assertFalse(actions['auto_release'])
        self.assertFalse(actions['auto_set_mode_hold'])
        self.assertFalse(actions['auto_enable_tx'])
        self.assertFalse(actions['auto_resume_mission'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
