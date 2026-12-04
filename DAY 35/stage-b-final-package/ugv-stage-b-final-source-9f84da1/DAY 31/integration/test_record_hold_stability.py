import unittest

import json

from record_hold_stability import correlate_usb, events_for, journal_window, uptime_sources


def safe(**updates):
    row = dict(usb_events=[], pi_boot_id='boot', owner_pid=42, fc_uptime_ms=100,
               fc_uptime_sources={'ATTITUDE': 100}, journal_cursor='anchor', journal_covered=True,
               heartbeat_reason=None, web_mode='INACTIVE', release_timers={},
               mode=4, heartbeat_age_s=0.3, pwm_fresh=True, errors={},
               undervoltage_flags=0, disarmed=True, inhibit=True, stop_latch=True,
               movement_allowed=False, tx_enabled=False, sent=0, release_permit=None,
               brake_release='HOLD', release_blocker='BRAKE_SERVICE_REQUIRED',
               servo_pwm=[999, 999])
    row.update(updates)
    if 'fc_uptime_ms' in updates and 'fc_uptime_sources' not in updates:
        row['fc_uptime_sources'] = {'ATTITUDE': row['fc_uptime_ms']}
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
        row = safe(usb_events=[{'cursor': 'x', 'kind': 'usb_overcurrent'}])
        self.assertIn('usb_overcurrent', events_for(row, None, seen, 1))
        self.assertEqual(events_for(row, row, seen, 1), [])

    def test_stale_telemetry_gap_and_inhibit(self):
        events = events_for(safe(heartbeat_age_s=2, inhibit=False, usb_events=None,
                                 undervoltage_flags=1), safe(), set(), 11)
        for event in ('telemetry_invalid', 'sample_gap', 'hold_or_protection_invalid',
                      'usb_journal_unavailable', 'pi_undervoltage'):
            self.assertIn(event, events)

    def test_short_disconnect_and_reconnect_between_samples(self):
        def entry(cursor, stamp, message):
            return dict(__CURSOR=cursor, __MONOTONIC_TIMESTAMP=str(stamp),
                        __REALTIME_TIMESTAMP='100', _BOOT_ID='boot', MESSAGE=message)

        anchor = entry('a', 0, 'baseline')
        batch = [
            entry('b', 2, 'USB over-current change'),
            entry('c', 3, 'usb 1-2: USB disconnect'),
            entry('d', 5, 'Product: Pixhawk6C-BL'),
            entry('e', 8, 'Product: Pixhawk6C'),
        ]
        first = journal_window('\n'.join(map(json.dumps, [anchor, *batch[:2]])), 'boot', 'a')
        next_window = journal_window('\n'.join(map(json.dumps, batch[1:])), 'boot', first['cursor'])
        self.assertEqual(next_window['cursor'], 'e')
        # Recorder aborts at the first affected sample. The parser can correlate
        # a complete incident when all messages are present in an available window.
        incident = correlate_usb(first['events'])
        correlate_usb(next_window['events'], incident)
        all_events = first['events'] + next_window['events']
        self.assertEqual([e['kind'] for e in all_events], [
            'usb_overcurrent', 'usb_disconnect', 'usb_bootloader', 'usb_enumeration'])
        self.assertEqual({e['incident_id'] for e in all_events}, {'b'})
        self.assertEqual(correlate_usb([
            {'cursor': 'new', 'monotonic_us': 10, 'kind': 'usb_overcurrent'}],
            dict(incident))['id'], 'new')
        self.assertEqual(correlate_usb([{'cursor': 'f', 'monotonic_us': 16_000_000}],
                                       incident)['id'], 'f')

    def test_rotation_loss_and_boot_change_fail_closed(self):
        row = dict(__CURSOR='new', __MONOTONIC_TIMESTAMP='12', _BOOT_ID='boot', MESSAGE='quiet')
        with self.assertRaisesRegex(ValueError, 'anchor missing'):
            journal_window(json.dumps(row), 'boot', 'old')
        with self.assertRaisesRegex(ValueError, 'boot'):
            journal_window(json.dumps(row), 'other', 'new')
        row['MESSAGE'] = 'Missed 4 kernel messages'
        with self.assertRaisesRegex(ValueError, 'dropped'):
            journal_window(json.dumps(row), 'boot', 'new')

    def test_fresh_attitude_supplies_uptime_without_rc(self):
        self.assertEqual(uptime_sources({'attitude': dict(fresh=True, valid=True,
                         age_s=0.2, time_boot_ms=40), 'rc': dict(age_s=2, time_boot_ms=30)}),
                         {'ATTITUDE': 40})
        row = safe(fc_uptime_sources={'ATTITUDE': 40})
        prior = safe(fc_uptime_sources={'RC_CHANNELS': 500})
        self.assertIn('fc_uptime_continuity_unknown', events_for(row, prior, set(), 1))

    def test_missing_cursor_or_active_release_timer_cannot_pass(self):
        labels = events_for(safe(journal_cursor=None, release_timers={'release_remaining_s': 0}),
                            None, set(), 1)
        self.assertIn('usb_journal_unavailable', labels)
        self.assertIn('hold_or_protection_invalid', labels)


if __name__ == '__main__':
    unittest.main()
