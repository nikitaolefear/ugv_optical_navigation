import unittest

from preflight import report
from test_record_hold_stability import safe


def snapshot(**updates):
    return safe(**(dict(owner_active=True, serial_sole_owner=True, apply_only=1, service=0, journal_anchor='anchor') | updates))


class Preflight(unittest.TestCase):
    def test_ready_with_anchored_window(self):
        result = report(snapshot(fc_uptime_ms=120), snapshot())
        self.assertEqual(result['overall'], 'READY')
        self.assertEqual(result['physical_confirmation'], 'OPERATOR_REQUIRED')

    def test_first_snapshot_is_not_a_continuity_pass(self):
        result = report(snapshot())
        self.assertEqual(result['overall'], 'UNKNOWN')
        self.assertIsNone(result['fc_reboot_detected'])
        self.assertIsNone(result['checks']['kernel_coverage'])

    def test_wrong_anchor_has_unknown_coverage(self):
        result = report(snapshot(journal_anchor='wrong'), snapshot())
        self.assertEqual(result['overall'], 'UNKNOWN')
        self.assertIsNone(result['checks']['kernel_coverage'])

    def test_bootloader_and_regression_block(self):
        for row in (snapshot(usb_events=[{'kind': 'usb_bootloader'}]),
                    snapshot(fc_uptime_ms=50), snapshot(pi_boot_id='different')):
            self.assertEqual(report(row, snapshot())['overall'], 'BLOCKED')

    def test_unknown_serial_and_parameter(self):
        result = report(snapshot(serial_sole_owner=None, service=None), snapshot())
        self.assertEqual(result['overall'], 'UNKNOWN')
        self.assertEqual(result['apply_only_readback'], 'UNKNOWN')
        self.assertIsNone(report(None)['pi_reachable'])

    def test_manual_armed_or_allowance_blocks(self):
        for update in (dict(mode=0), dict(disarmed=False), dict(release_permit='old'),
                       dict(service=3), dict(tx_enabled=True), dict(owner_active=False)):
            self.assertEqual(report(snapshot(**update), snapshot())['overall'], 'BLOCKED')


if __name__ == '__main__':
    unittest.main()
