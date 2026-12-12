"""Separate pin check for the MAVFTP parser-fix candidate.

The historical independent test still pins observability candidate
9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9.
The previous re-acceptance tests still pin readback
41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918
and package 34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb.
Those historical files are left unchanged. This file records independent
SHA256 of the current parser-fix bytes.
"""
from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

DAY41 = Path(__file__).resolve().parents[1]
ROOT = DAY41.parent
READBACK = DAY41 / "full_fc_readback.py"
PACKAGE = DAY41 / "SHA256SUMS"
CANDIDATE = DAY41 / "candidate" / "ugv_brake.lua"
ACCEPTED = ROOT / "DAY 31" / "patches" / "web-manual-service" / "payload" / "pixhawk" / "ugv_brake.lua"
HISTORICAL_CANDIDATE_PIN = "9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9"
PREVIOUS_READBACK_PIN = "41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918"
PREVIOUS_PACKAGE_PIN = "34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb"
NEW_READBACK_PIN = "00c68b7178c31d82489f16e417bf23f7b2d8871fe31e29398cb15ac5ec3bb42a"
NEW_PACKAGE_PIN = "906a54d67582ce0cbf15a9a33a1e2740e7bdf5003f04465aa6f06b2436a203f6"
CURRENT_CANDIDATE_PIN = "626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217"
ACCEPTED_LUA_PIN = "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7"


class NewReadbackPinTests(unittest.TestCase):
    def test_independent_sha256_is_the_parser_fix_readback(self):
        digest = hashlib.sha256(READBACK.read_bytes()).hexdigest()
        self.assertEqual(digest, NEW_READBACK_PIN)
        self.assertNotEqual(digest, PREVIOUS_READBACK_PIN)

    def test_independent_sha256_is_the_parser_fix_package(self):
        digest = hashlib.sha256(PACKAGE.read_bytes()).hexdigest()
        self.assertEqual(digest, NEW_PACKAGE_PIN)
        self.assertNotEqual(digest, PREVIOUS_PACKAGE_PIN)
        listed = 0
        for line in PACKAGE.read_text(encoding="utf-8").splitlines():
            expected, name = line.split(None, 1)
            actual = hashlib.sha256((DAY41 / name).read_bytes()).hexdigest()
            self.assertEqual(actual, expected, name)
            listed += 1
        self.assertEqual(listed, 25)

    def test_observability_candidate_pin_is_unchanged(self):
        digest = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
        self.assertEqual(digest, CURRENT_CANDIDATE_PIN)
        self.assertNotEqual(digest, HISTORICAL_CANDIDATE_PIN)
        self.assertEqual(hashlib.sha256(ACCEPTED.read_bytes()).hexdigest(), ACCEPTED_LUA_PIN)

    def test_historical_independent_test_still_pins_the_old_candidate(self):
        source = (DAY41 / "independent-acceptance" / "test_independent_negative_acceptance.py").read_text(
            encoding="utf-8")
        self.assertIn(HISTORICAL_CANDIDATE_PIN, source)
        self.assertNotIn(CURRENT_CANDIDATE_PIN, source)

    def test_historical_reacceptance_tests_still_pin_the_previous_readback(self):
        source = (DAY41 / "parser-independent-acceptance" / "test_final_reacceptance_negative.py").read_text(
            encoding="utf-8")
        self.assertIn(PREVIOUS_READBACK_PIN, source)
        self.assertIn(PREVIOUS_PACKAGE_PIN, source)
        self.assertNotIn(NEW_READBACK_PIN, source)

    def test_transition_tool_pins_the_new_readback(self):
        source = (DAY41 / "web_manual_profile_transition.py").read_text(encoding="utf-8")
        self.assertIn(NEW_READBACK_PIN, source)
        self.assertNotIn(PREVIOUS_READBACK_PIN, source)

    def test_brake_pwm_call_count_is_unchanged(self):
        accepted = ACCEPTED.read_text(encoding="utf-8")
        candidate = CANDIDATE.read_text(encoding="utf-8")
        self.assertEqual(accepted.count("set_output_pwm"), 8)
        self.assertEqual(candidate.count("set_output_pwm"), 8)


if __name__ == "__main__":
    unittest.main()
