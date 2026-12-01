import unittest

from record_hold_stability import events_for


def safe(**updates):
    row = dict(usb_events=[], pi_boot_id='boot', owner_pid=42, fc_uptime_ms=100,
               mode=4, heartbeat_age_s=0.3, pwm_fresh=True, errors={},
               undervoltage_flags=0, disarmed=True, inhibit=True, stop_latch=True,
               movement_allowed=False, tx_enabled=False, sent=0, release_permit=None,
               brake_release='HOLD', release_blocker='BRAKE_SERVICE_REQUIRED',
               servo_pwm=[999, 999])
    row.update(updates)
    return row


class Recorder(unittest.TestCase):
    def test_safe(self):
        self.assertEqual(events_for(safe(fc_uptime_ms=120), safe(), set(), 2), [])

    def test_reboots_and_mode_change(self):
        events = events_for(safe(pi_boot_id='new', owner_pid=43, fc_uptime_ms=1, mode=0),
                            safe(), set(), 2)
        for event in ('pi_boot_changed', 'owner_pid_changed', 'fc_uptime_regressed',
                      'mode_changed', 'hold_or_protection_invalid'):
            self.assertIn(event, events)

    def test_usb_overcurrent_and_deduplication(self):
        seen = set()
        row = safe(usb_events=[{'cursor': 'x', 'message': 'USB over-current change'}])
        self.assertIn('usb_overcurrent', events_for(row, None, seen, 1))
        self.assertEqual(events_for(row, row, seen, 1), [])

    def test_stale_telemetry_gap_and_inhibit(self):
        events = events_for(safe(heartbeat_age_s=2, inhibit=False, usb_events=None,
                                 undervoltage_flags=1), safe(), set(), 11)
        for event in ('telemetry_invalid', 'sample_gap', 'hold_or_protection_invalid',
                      'usb_journal_unavailable', 'pi_undervoltage'):
            self.assertIn(event, events)


if __name__ == '__main__':
    unittest.main()
