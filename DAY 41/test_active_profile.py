"""Offline checks for active Lua profile verification. No Pixhawk is opened."""
from __future__ import annotations

import ast
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import active_profile as active
import web_manual_profile_transition as profile

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / "DAY 31" / "patches" / "web-manual-service" / "payload" / "pixhawk" / "ugv_brake.lua"
ADMITTED = {name: True for name in active.ADMISSION}
SESSION = 1000
SESSION_FLOOR = 800
FC_TIME = 1200


def observation(branch, **changes):
    row = {
        "restart_confirmed": True,
        "window_opened": True,
        "window_opened_at": 10.0,
        "decided_at": 10.4,
        "session": SESSION,
        "session_floor_ms": SESSION_FLOOR,
        "fc_time_boot_ms": FC_TIME,
        "timeout": False,
        "lua_error": None,
        "profile_matches": True,
        "candidate_matches": True,
        "command_ack": None,
        "messages": [{
            "text": f"UGVB_PROFILE {branch} {SESSION} {FC_TIME}",
            "received_at": 10.2,
            "session": SESSION,
        }],
    }
    row.update(changes)
    return row


class FakePort:
    def __init__(self, evidence):
        self.evidence = evidence
        self.reads = 0

    def read_observation(self, _profile):
        self.reads += 1
        return dict(self.evidence)


class ActiveProfileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.journal = profile.Journal(Path(self.directory.name) / "intent.json")
        self.journal.save({"phase": "lua_restart_confirmed", "profile": "web-manual", "boot_id": "boot",
                           "restart_before_boot_ms": SESSION_FLOOR})

    def tearDown(self):
        self.directory.cleanup()

    def test_correct_hold_only_profile(self):
        result = active.confirm("hold-only", observation("APPLY_ONLY"))
        self.assertTrue(result["confirmed"])
        self.assertEqual(result["branch"], "APPLY_ONLY")
        self.assertFalse(result["release_permitted"])

    def test_correct_web_manual_profile(self):
        result = active.confirm("web-manual", observation("WEB_MANUAL"))
        self.assertTrue(result["confirmed"])
        self.assertEqual(result["status"], "ACTIVE_PROFILE_CONFIRMED")
        self.assertFalse(result["movement"])

    def test_missing_profile_evidence(self):
        bare = observation("WEB_MANUAL", messages=[], profile_matches=True,
                           candidate_matches=True, command_ack=0)
        result = active.confirm("web-manual", bare)
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["status"], "ACTIVE_PROFILE_UNCONFIRMED")
        self.assertEqual(result["reason"], "missing profile evidence")
        self.assertFalse(result["release_permitted"])
        self.assertFalse(result["movement"])
        self.assertFalse(result["inhibit_removal"])
        self.assertFalse(result["retry"])

    def test_stale_profile_evidence(self):
        stale = observation("WEB_MANUAL", messages=[{
            "text": f"UGVB_PROFILE WEB_MANUAL {SESSION} {FC_TIME}",
            "received_at": 9.5,
            "session": SESSION,
        }])
        result = active.confirm("web-manual", stale)
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "stale profile evidence")
        late = observation("WEB_MANUAL", decided_at=13.0)
        self.assertEqual(active.confirm("web-manual", late)["reason"], "stale profile evidence")

    def test_incorrect_profile(self):
        result = active.confirm("web-manual", observation("APPLY_ONLY"))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "incorrect profile")

    def test_restart_timeout(self):
        result = active.confirm("web-manual", observation("WEB_MANUAL", timeout=True, messages=[]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "restart timeout")

    def test_lua_initialization_failure(self):
        failed = observation("WEB_MANUAL", lua_error="Lua: ugv_brake.lua")
        self.assertEqual(active.confirm("web-manual", failed)["reason"], "Lua initialization failure")
        not_ready = observation("WEB_MANUAL", messages=[{
            "text": f"UGVB_PROFILE WEB_MANUAL NOT_READY {SESSION} {FC_TIME}",
            "received_at": 10.2,
            "session": SESSION,
        }])
        self.assertEqual(active.confirm("web-manual", not_ready)["reason"], "Lua initialization failure")

    def test_recovery_to_hold_only(self):
        self.journal.save({"phase": "lua_restart_confirmed", "profile": "hold-only", "boot_id": "boot",
                           "restart_before_boot_ms": SESSION_FLOOR})
        port = FakePort(dict(observation("APPLY_ONLY"), candidate_matches=True, pwm=[999, 999]))
        result = active.observe(port, self.journal, ADMITTED, "hold-only")
        self.assertTrue(result["confirmed"])
        self.assertEqual(result["branch"], "APPLY_ONLY")
        self.assertFalse(result["release_permitted"])
        self.assertEqual(self.journal.load()["phase"], "active_profile_confirmed")

    def test_failed_observation_is_not_retried(self):
        port = FakePort(dict(observation("APPLY_ONLY"), candidate_matches=True, pwm=[999, 999]))
        with self.assertRaisesRegex(RuntimeError, "incorrect profile"):
            active.observe(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(self.journal.load()["phase"], "active_profile_unconfirmed")
        with self.assertRaisesRegex(RuntimeError, "not retried"):
            active.observe(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.reads, 1)

    def test_missing_admission_and_no_commands(self):
        flags = dict(ADMITTED, active_profile_admitted=False)
        with self.assertRaisesRegex(RuntimeError, "admission"):
            active.observe(FakePort({}), self.journal, flags, "web-manual")
        with patch("sys.argv", ["active_profile.py", "web-manual"]):
            with self.assertRaises(SystemExit):
                active.main()
        source = Path(active.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        calls = [node.func.attr for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        self.assertNotIn("param_set_send", calls)
        self.assertNotIn("command_long_send", calls)

    def test_candidate_is_observability_only(self):
        accepted = ACCEPTED.read_bytes()
        candidate = active.CANDIDATE.read_bytes()
        self.assertEqual(hashlib.sha256(accepted).hexdigest(), active.ACCEPTED_SHA256)
        self.assertEqual(hashlib.sha256(candidate).hexdigest(), active.CANDIDATE_SHA256)
        text = candidate.decode("utf-8")
        self.assertIn("UGVB_PROFILE", text)
        self.assertIn("profile_session", text)
        self.assertIn('profile_name = "WEB_MANUAL"', text)
        self.assertIn('profile_name = "APPLY_ONLY"', text)
        self.assertEqual(accepted.decode("utf-8").count("set_output_pwm"), text.count("set_output_pwm"))
        self.assertNotIn("UGVB_PROFILE", accepted.decode("utf-8"))

    def test_legacy_text_without_session_token_is_rejected(self):
        delayed = observation("WEB_MANUAL", session="current", messages=[{
            "text": "UGVB_PROFILE WEB_MANUAL 50",
            "received_at": 10.2,
            "session": "current",
        }])
        result = active.confirm("web-manual", delayed)
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["status"], "ACTIVE_PROFILE_UNCONFIRMED")

    def test_command_ack_without_init_is_not_restart(self):
        result = active.confirm("web-manual", observation(
            "WEB_MANUAL", restart_confirmed=False, command_ack=0,
            messages=[{
                "text": f"UGVB_PROFILE WEB_MANUAL {SESSION} {FC_TIME}",
                "received_at": 10.2,
                "session": SESSION,
            }]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "restart is not confirmed")

    def test_millis_must_match_fc_clock(self):
        parsed = active.parse_profile_text("UGVB_PROFILE WEB_MANUAL 50")
        self.assertEqual(parsed["millis"], 50)
        result = active.confirm("web-manual", observation(
            "WEB_MANUAL", session=SESSION, fc_time_boot_ms=FC_TIME, messages=[{
                "text": f"UGVB_PROFILE WEB_MANUAL {SESSION} 50",
                "received_at": 10.2,
                "session": SESSION,
            }]))
        self.assertFalse(result["confirmed"])

    def test_unknown_session_duplicates_are_rejected(self):
        result = active.confirm("web-manual", observation("WEB_MANUAL", session="current", messages=[
            {"text": "UGVB_PROFILE WEB_MANUAL 900", "received_at": 10.15, "session": "current"},
            {"text": "UGVB_PROFILE WEB_MANUAL 1200", "received_at": 10.25, "session": "current"},
        ]))
        self.assertFalse(result["confirmed"])

    def test_wrong_session_token_is_stale(self):
        result = active.confirm("web-manual", observation(
            "WEB_MANUAL", session=SESSION, messages=[{
                "text": f"UGVB_PROFILE WEB_MANUAL 50 {FC_TIME}",
                "received_at": 10.2,
                "session": 50,
            }]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "stale profile evidence")

    def test_source_does_not_hardcode_session_or_restart(self):
        source = Path(active.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"restart_confirmed": True', source)
        self.assertNotIn('"session": "current"', source)

    def test_telemetry_loss_stays_unconfirmed(self):
        result = active.confirm("web-manual", observation("WEB_MANUAL", timeout=True, messages=[]))
        self.assertFalse(result["confirmed"])
        self.assertFalse(result["release_permitted"])

    def test_old_session_fresh_messages_after_ack_are_rejected(self):
        old = 50
        result = active.confirm("web-manual", observation(
            "WEB_MANUAL", session=old, session_floor_ms=SESSION_FLOOR, messages=[{
                "text": f"UGVB_PROFILE WEB_MANUAL {old} {FC_TIME}",
                "received_at": 10.2,
                "session": old,
            }]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["status"], "ACTIVE_PROFILE_UNCONFIRMED")
        self.assertEqual(result["reason"], "stale profile evidence")

    def test_missing_session_floor_stays_blocked(self):
        result = active.confirm("web-manual", observation("WEB_MANUAL", session_floor_ms=None))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "stale profile evidence")

    def test_clock_and_pwm_without_new_session_do_not_confirm(self):
        result = active.confirm("web-manual", observation(
            "WEB_MANUAL", session=SESSION_FLOOR, session_floor_ms=SESSION_FLOOR,
            profile_matches=True, candidate_matches=True, command_ack=0, messages=[{
                "text": f"UGVB_PROFILE WEB_MANUAL {SESSION_FLOOR} {FC_TIME}",
                "received_at": 10.2,
                "session": SESSION_FLOOR,
            }]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "stale profile evidence")


if __name__ == "__main__":
    unittest.main()
