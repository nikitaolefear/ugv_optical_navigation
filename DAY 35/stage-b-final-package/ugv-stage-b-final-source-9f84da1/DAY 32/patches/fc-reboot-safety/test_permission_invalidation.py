"""Integration-style tests: safety_serial bump reaches permit/lease consumers."""
import unittest

from fc_boot_guard import ControlSession, safety_actions_on_reboot


class PermissionInvalidation(unittest.TestCase):
    def setUp(self):
        self.s = ControlSession()
        self.s.ingest_boot_ms(100_000)
        self.s.bind_ready_epoch()
        self.s.stop_latched = False
        self.assertTrue(self.s.authorize_release('lease-1', now=10.0, lease_s=1.0))
        self.assertTrue(self.s.release_permitted(now=10.1))
        self.serial_before = self.s.heartbeat_safety_serial
        self.session_before = self.s.session_id
        self.telemetry_before = self.s.telemetry_generation

    def test_fc_reboot_invalidates_release_lease_commands_telemetry_session(self):
        r = self.s.ingest_boot_ms(200)
        self.assertTrue(r['reboot'])
        self.assertEqual(self.s.heartbeat_safety_serial, self.serial_before + 1)
        self.assertIsNone(self.s.permit_id)
        self.assertIsNone(self.s.lease_until)
        self.assertIsNone(self.s.ready_epoch)
        self.assertIsNone(self.s.last_command)
        self.assertEqual(self.s.telemetry_generation, self.telemetry_before + 1)
        self.assertEqual(self.s.session_id, self.session_before + 1)
        self.assertFalse(self.s.release_permitted(now=10.2))

    def test_after_reboot_no_auto_release_traction_mission_tx(self):
        self.s.ingest_boot_ms(50)
        g = self.s.after_reconnect_guards()
        self.assertTrue(g['needs_new_release_auth'])
        self.assertFalse(g['auto_release'])
        self.assertTrue(g['auto_traction'])  # movement/tx remain false
        self.assertTrue(g['auto_mission'])
        self.assertTrue(g['auto_tx'])
        self.assertTrue(g['stop_apply_priority'])
        self.assertEqual(self.s.brake_command, 'APPLY')
        self.assertTrue(g['needs_new_release_auth'])
        # STOP latch must survive FC reboot invalidation.
        s2 = ControlSession()
        s2.stop_latched = True
        s2.ingest_boot_ms(1000)
        s2.invalidate('fc_reboot')
        self.assertTrue(s2.stop_latched)
        self.assertFalse(s2.authorize_release('blocked', now=1.0))

    def test_stale_permit_cannot_survive_serial_bump(self):
        # Simulate consumer that only checked permit_id without epoch (anti-pattern).
        orphan_permit = self.s.permit_id
        self.s.ingest_boot_ms(1)
        self.assertEqual(orphan_permit, 'lease-1')
        self.assertIsNone(self.s.permit_id)
        # Even if something restored permit_id alone, release_permitted still fails.
        self.s.permit_id = orphan_permit
        self.s.lease_until = 99.0
        self.assertFalse(self.s.release_permitted(now=10.5))

    def test_new_explicit_auth_required_after_bind(self):
        self.s.ingest_boot_ms(10)
        self.assertFalse(self.s.authorize_release('lease-2', now=20.0))  # no ready_epoch
        self.s.bind_ready_epoch()
        self.s.stop_latched = False
        self.assertTrue(self.s.authorize_release('lease-2', now=20.0))
        self.assertTrue(self.s.release_permitted(now=20.1))

    def test_safety_actions_list_matches_consumers(self):
        actions = safety_actions_on_reboot()
        for key in ('clear_release_permit', 'clear_web_manual_lease', 'clear_ready_epoch',
                    'bump_heartbeat_safety_serial', 'require_new_explicit_release_auth'):
            self.assertTrue(actions[key], key)

    def test_untrusted_uptime_does_not_restore_permit(self):
        # Ambiguous uptime must not create/restore auth. Clearing consumers first.
        self.s.permit_id = None
        self.s.ready_epoch = None
        self.s.lease_until = None
        self.s.ingest_boot_ms(None)
        self.assertFalse(self.s.boot.trusted)
        self.assertFalse(self.s.release_permitted(now=11.0))
        self.assertFalse(self.s.authorize_release('x', now=11.0))
        # Foreign / late packets likewise must not re-bind epoch implicitly.
        self.s.ingest_boot_ms(1, sysid=255, compid=190)
        self.assertIsNone(self.s.ready_epoch)
        self.assertFalse(self.s.release_permitted(now=11.1))


if __name__ == '__main__':
    unittest.main(verbosity=2)
