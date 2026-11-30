# Offline: WEB command-chain contracts after 18:05 FAIL diagnosis.
import unittest
from pathlib import Path
from unittest.mock import Mock

from production_stop.bench_brake_link import BenchBrakeLink


ROOT = Path(__file__).resolve().parent


class WebCommandChainContracts(unittest.TestCase):
    def test_lua_direct_does_not_require_rc_valid(self):
        lua = (ROOT / "pixhawk" / "ugv_brake.lua").read_text(encoding="utf-8")
        self.assertIn("WEB direct (profile 2)", lua)
        self.assertIn("local manual_release = direct or", lua)
        self.assertIn("if service and not direct then", lua)
        self.assertNotIn("local manual_release = direct and rc_valid", lua)

    def test_hmi_web_skips_confirm_apply_immediate(self):
        js = (ROOT / "patches" / "web-hmi-timing-1827" / "payload" / "frontend" / "brakes.js").read_text(
            encoding="utf-8")
        self.assertIn("current.service_mode !== 'WEB'", js)
        self.assertIn("grant = null;", js)
        self.assertIn("await send('apply');", js)
        self.assertIn("applyDisabledReason", js)
        self.assertTrue(js.lstrip().startswith("'use strict';"), "brakes.js must quote use strict")
        self.assertIn("brake-diag", js)
        release_handler = js.split("release?.addEventListener('click'")[1]
        self.assertIn("window.confirm", release_handler)
        self.assertIn("!== 'WEB'", release_handler)

    def test_recorder_covers_full_window_plus_post(self):
        src = (ROOT / "web_no_elrs_physical_cycle.py").read_text(encoding="utf-8")
        self.assertIn("RELEASE_WINDOW_S = 15.0", src)
        self.assertIn("POST_RECORD_S = 10.0", src)
        self.assertIn("PROFILE_LEAD_S = 16.0", src)
        self.assertIn("MIN_SETUP_REMAIN_S = 20.0", src)
        self.assertNotIn("else time.time() < start + 12)", src)
        self.assertNotIn("start - 23 - time.time()", src)
        self.assertIn("WEB_APPLY", src)
        self.assertIn("BENCH_STOP", src)

    def test_owner_keep_lease_and_window_unchanged(self):
        link = BenchBrakeLink(
            Mock(clock=Mock(return_value=10.0), heartbeat_safety_serial=1),
            Mock(), Mock(), Mock(), lambda: {},
            inhibited=lambda: True, write=lambda *a: 0, web_direct=True,
        )
        self.assertEqual(link.LEASE, .350)
        self.assertEqual(link.release_s, 15.0)
        link.phase = "BENCH_READY"
        link.ready_epoch = 1
        link.accept_web_release("r1", 7)
        self.assertTrue(link.keep_web_release("r1", 7, 10.1))
        self.assertEqual(link.web_release_blocker(10.1), "BRAKE_RELEASE_ALREADY_REQUESTED")


if __name__ == "__main__":
    unittest.main()