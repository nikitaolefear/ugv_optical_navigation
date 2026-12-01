"""Offline tests for hold_stability_recorder event detection."""
import unittest

from hold_stability_recorder import detect_events


class DetectEvents(unittest.TestCase):
    def test_mode_change_and_pixhawk_reboot(self):
        prev = {'ok': True, 'pi_boot_id': 'a', 'fc_time_boot_ms': 100000,
                'pixhawk_mode': 4, 'tty_acm': '/dev/ttyACM1|', 'kernel_usb_tail': '',
                'heartbeat_age_s': 0.2, 'stop_latch': True, 'movement_allowed': False,
                'tx_enabled': False, 'brake_release': 'HOLD', 'inhibit': '444 root:root',
                'owner_pid': 1}
        cur = dict(prev)
        cur['pixhawk_mode'] = 0
        cur['fc_time_boot_ms'] = 500
        events = detect_events(prev, cur)
        self.assertIn('mode_change', events)
        self.assertIn('pixhawk_reboot_suspected', events)

    def test_pi_reboot_and_usb_over_current(self):
        prev = {'ok': True, 'pi_boot_id': 'old', 'fc_time_boot_ms': 10,
                'pixhawk_mode': 4, 'tty_acm': 'a', 'kernel_usb_tail': 'idle',
                'heartbeat_age_s': 0.1, 'stop_latch': True, 'movement_allowed': False,
                'tx_enabled': False, 'brake_release': 'HOLD', 'inhibit': 'x',
                'owner_pid': 1}
        cur = dict(prev)
        cur['pi_boot_id'] = 'new'
        cur['kernel_usb_tail'] = 'usb usb1-port2: over-current change #1'
        cur['tty_acm'] = 'b'
        events = detect_events(prev, cur)
        self.assertIn('raspberry_pi_reboot', events)
        self.assertIn('usb_over_current', events)
        self.assertIn('usb_reconnect_or_tty_change', events)

    def test_ssh_failure_marked(self):
        self.assertEqual(detect_events({'ok': True}, {'ok': False}),
                         ['telemetry_loss_or_ssh_failure'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
