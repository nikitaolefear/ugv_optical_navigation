"""Independent pin check for the current observability candidate.

The historical independent test still pins the pre-token candidate
9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9.
That historical test and report are left unchanged. This file records a
separate pin after an independent SHA256 of the current candidate bytes.
"""
from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

DAY41 = Path(__file__).resolve().parents[1]
ROOT = DAY41.parent
ACCEPTED = ROOT / "DAY 31" / "patches" / "web-manual-service" / "payload" / "pixhawk" / "ugv_brake.lua"
CANDIDATE = DAY41 / "candidate" / "ugv_brake.lua"
HISTORICAL_PIN = "9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9"
ACCEPTED_PIN = "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7"


class NewCandidatePinTests(unittest.TestCase):
    def test_independent_sha256_is_the_current_candidate(self):
        digest = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
        self.assertEqual(digest, "626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217")
        self.assertNotEqual(digest, HISTORICAL_PIN)

    def test_accepted_lua_pin_is_unchanged(self):
        self.assertEqual(hashlib.sha256(ACCEPTED.read_bytes()).hexdigest(), ACCEPTED_PIN)

    def test_pwm_call_count_is_unchanged(self):
        accepted = ACCEPTED.read_text(encoding="utf-8")
        candidate = CANDIDATE.read_text(encoding="utf-8")
        self.assertEqual(accepted.count("set_output_pwm"), 8)
        self.assertEqual(candidate.count("set_output_pwm"), 8)
        self.assertIn("profile_session = millis()", candidate)
        self.assertIn("UGVB_PROFILE", candidate)
        self.assertNotIn("UGVB_PROFILE", accepted)

    def test_historical_independent_test_still_pins_the_old_candidate(self):
        source = (DAY41 / "independent-acceptance" / "test_independent_negative_acceptance.py").read_text(
            encoding="utf-8")
        self.assertIn(HISTORICAL_PIN, source)
        self.assertNotIn("626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217", source)

    def test_package_and_active_profile_pin_the_new_candidate(self):
        manifest = (DAY41 / "WEB-MANUAL-INSTALL-MANIFEST.json").read_text(encoding="utf-8")
        active = (DAY41 / "active_profile.py").read_text(encoding="utf-8")
        self.assertIn("626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217", manifest)
        self.assertIn("626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217", active)
        self.assertNotIn(HISTORICAL_PIN, active)


if __name__ == "__main__":
    unittest.main()
