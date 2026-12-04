"""Scenario regression tests for FC reboot BootGuard (cases 1–12)."""
import unittest

from fc_boot_guard import (
    BootGuard, ControlSession, is_uint32_wrap, note_boot_ms, safety_actions_on_reboot,
    UINT32_MOD,
)


class Scenarios(unittest.TestCase):
    def test_01_real_reboot_same_owner_pid_watermark(self):
        g = BootGuard()
        self.assertFalse(g.observe(1_487_656)['reboot'])
        # Same process watermark, FC restarts near zero (Day 31 class).
        r = g.observe(500)
        self.assertTrue(r['reboot'])
        self.assertEqual(r['reason'], 'uptime_regression')
        self.assertEqual(g.reboot_count, 1)

    def test_02_time_boot_ms_regression(self):
        g = BootGuard()
        g.observe(50_000)
        self.assertTrue(g.observe(10)['reboot'])

    def test_03_uint32_overflow_not_reboot(self):
        g = BootGuard()
        prev = UINT32_MOD - 100
        g.observe(prev)
        r = g.observe(50)
        self.assertFalse(r['reboot'])
        self.assertEqual(r['reason'], 'uint32_wrap')
        self.assertTrue(is_uint32_wrap(prev, 50))

    def test_04_late_packet_ignored(self):
        g = BootGuard()
        g.observe(10_000)
        r = g.observe(9_800)  # 200 ms backward < slack
        self.assertTrue(r['ignored'])
        self.assertFalse(r['reboot'])
        self.assertEqual(g.last_fc_boot_ms, 10_000)

    def test_05_unordered_packets_keep_watermark(self):
        g = BootGuard()
        g.observe(5_000)
        g.observe(5_100)
        r = g.observe(5_050)
        self.assertEqual(r['reason'], 'late_or_reordered')
        self.assertEqual(g.last_fc_boot_ms, 5_100)
        self.assertFalse(r['reboot'])

    def test_06_duplicate_packet(self):
        g = BootGuard()
        g.observe(100)
        r = g.observe(100)
        self.assertEqual(r['reason'], 'duplicate')
        self.assertFalse(r['reboot'])

    def test_07_foreign_sysid_compid(self):
        g = BootGuard()
        g.observe(1000, sysid=1, compid=1)
        r = g.observe(10, sysid=255, compid=190)
        self.assertTrue(r['ignored'])
        self.assertEqual(r['reason'], 'foreign_source')
        self.assertFalse(r['reboot'])
        self.assertEqual(g.last_fc_boot_ms, 1000)

    def test_08_missing_untrusted_uptime(self):
        g = BootGuard()
        g.observe(1000)
        r = g.observe(None)
        self.assertEqual(r['reason'], 'untrusted_uptime')
        self.assertFalse(g.trusted)
        # Must not advance or clear watermark via garbage.
        self.assertEqual(g.last_fc_boot_ms, 1000)

    def test_09_usb_reconnect_without_fc_reboot(self):
        g = BootGuard()
        g.observe(20_000)
        # USB re-enum but FC kept running → monotonic uptime.
        r = g.observe(20_500)
        self.assertFalse(r['reboot'])
        self.assertEqual(r['reason'], 'advance')

    def test_10_reboot_without_long_heartbeat_gap(self):
        g = BootGuard()
        g.observe(8_000)
        # Immediate regression as if gap ≤ timeout.
        self.assertTrue(g.observe(120)['reboot'])

    def test_11_multiple_sequential_reboots(self):
        g = BootGuard()
        g.observe(9_000)
        self.assertTrue(g.observe(100)['reboot'])
        g.observe(2_000)
        self.assertTrue(g.observe(50)['reboot'])
        self.assertEqual(g.reboot_count, 2)

    def test_12_heartbeat_loss_then_recover_via_session(self):
        s = ControlSession()
        s.ingest_boot_ms(3_000)
        s.bind_ready_epoch()
        s.stop_latched = False
        self.assertTrue(s.authorize_release('p1', now=1.0))
        self.assertTrue(s.release_permitted(now=1.1))
        s.on_heartbeat_loss_then_recover(3_500)
        self.assertIsNone(s.permit_id)
        self.assertFalse(s.release_permitted(now=1.2))
        guards = s.after_reconnect_guards()
        self.assertTrue(guards['needs_new_release_auth'])
        self.assertFalse(guards['auto_release'])


class CompatAndActions(unittest.TestCase):
    def test_note_boot_ms_wrapper(self):
        state = {}
        self.assertFalse(note_boot_ms(state, 10_000))
        self.assertTrue(note_boot_ms(state, 10))  # >> reorder slack

    def test_safety_actions_forbid_auto_control(self):
        a = safety_actions_on_reboot()
        self.assertTrue(a['bump_heartbeat_safety_serial'])
        self.assertTrue(a['clear_release_permit'])
        self.assertTrue(a['require_new_explicit_release_auth'])
        self.assertFalse(a['auto_release'])
        self.assertFalse(a['auto_enable_tx'])
        self.assertFalse(a['auto_resume_mission'])
        self.assertFalse(a['auto_resume_traction'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
