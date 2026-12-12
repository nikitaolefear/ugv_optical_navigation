"""Independent negative acceptance tests for the DAY 41 WEB MANUAL package.

These tests do not modify candidate files. They import the packaged modules
from DAY 41. No serial port is opened. No production dependency is mocked to
force a PASS of live behaviour.

Tests in SafetyGatesTests expect fail-closed behaviour that the candidate
already implements. Tests in FreshnessAcceptanceTests and ConfirmationRigorTests
state the independent acceptance criteria. A FAIL there is a package defect,
not a harness error.
"""
from __future__ import annotations

import ast
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

DAY41 = Path(__file__).resolve().parents[1]
ROOT = DAY41.parent
if str(DAY41) not in sys.path:
    sys.path.insert(0, str(DAY41))

import active_profile as active
import full_fc_readback as readback
import lua_restart as restart
import start_web_manual as launcher
import web_manual_profile_transition as transition


def _observation(branch="WEB_MANUAL", **changes):
    row = {
        "restart_confirmed": True,
        "window_opened": True,
        "window_opened_at": 10.0,
        "decided_at": 10.4,
        "session": "current",
        "timeout": False,
        "lua_error": None,
        "profile_matches": True,
        "candidate_matches": True,
        "command_ack": 0,
        "messages": [{
            "text": f"UGVB_PROFILE {branch} 1200",
            "received_at": 10.2,
            "session": "current",
        }],
    }
    row.update(changes)
    return row


ADMITTED_TRANSITION = {name: True for name in transition.ADMISSION}
ADMITTED_RESTART = {name: True for name in restart.ADMISSION}
HOLD = {
    "UGVB_SERVICE": 0.0,
    "UGVB_APPLY_ONLY": 1.0,
    "UGVB_CH_APPLY": 999.0,
    "UGVB_CH_RELEASE": 2000.0,
    "RC_OPTIONS": 34.0,
    "SERVO5_FUNCTION": 94.0,
    "SERVO6_FUNCTION": 95.0,
}


class FakeTransitionPort:
    def __init__(self, params=None, lua_matches=True):
        self.params = dict(params or HOLD)
        self.lua_matches = lua_matches
        self.sets = []
        self.echo_queue = []

    def snapshot(self):
        return dict(self.params)

    def wait_hold_lease(self):
        return None

    def read_parameter(self, name):
        if self.echo_queue:
            echoed_name, echoed_value = self.echo_queue.pop(0)
            if echoed_name == name:
                return echoed_value
        return self.params[name]

    def read_parameters(self):
        return dict(self.params)

    def read_evidence(self):
        return {"parameters": dict(self.params), "lua_matches": self.lua_matches}

    def set_parameter(self, name, value):
        self.sets.append((name, value))
        self.echo_queue.append((name, value))
        self.params[name] = value


class SafetyGatesTests(unittest.TestCase):
    def test_seven_parameters_are_the_admission_set(self):
        self.assertEqual(readback.PARAMS, (
            "UGVB_SERVICE", "UGVB_APPLY_ONLY", "UGVB_CH_APPLY", "UGVB_CH_RELEASE",
            "RC_OPTIONS", "SERVO5_FUNCTION", "SERVO6_FUNCTION",
        ))

    def test_ftp_rejects_write_opcode_and_foreign_path(self):
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, 6, path="/APM/scripts/ugv_brake.lua")
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, readback.OPEN_RO, path="/APM/scripts/other.lua")
        for opcode in (readback.TERMINATE, readback.LIST, readback.OPEN_RO, readback.READ, readback.CRC):
            self.assertIn(opcode, (1, 3, 4, 5, 14))

    def test_wrong_fc_source_is_rejected_by_link_filter(self):
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("(message.get_srcSystem(), message.get_srcComponent()) != (1, 1)", source)
        self.assertTrue(transition.from_fc(1, 1))
        self.assertFalse(transition.from_fc(1, 2))
        self.assertFalse(transition.from_fc(255, 1))

    def test_unfinished_transition_forbids_release_and_forward_retry(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")
        port = FakeTransitionPort()
        port.params["UGVB_SERVICE"] = 3.0
        journal.save({"phase": "incomplete", "boot_id": "boot", "parameters": port.params})
        self.assertFalse(transition.release_permitted(journal.load()))
        self.assertFalse(transition.traction_permitted())
        with self.assertRaisesRegex(RuntimeError, "Unfinished"):
            transition.transition(port, journal, "to-web-manual", ADMITTED_TRANSITION, "boot")
        self.assertEqual(port.sets, [])

    def test_lua_restart_requires_ack_and_engine_texts(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")
        journal.save({"phase": "parameters_confirmed", "boot_id": "boot"})

        class AckOnlyPort:
            def __init__(self):
                self.restarts = 0

            def read_restart_evidence(self, _profile):
                return {
                    "firmware_472": True, "scr_enable": 1, "lua_matches": True,
                    "scripts_present": True, "pwm": [999, 999], "profile_matches": True,
                }

            def restart_scripting(self):
                self.restarts += 1
                return {"ack": 0, "stopped": False, "restarted": False, "lua_error": None}

        port = AckOnlyPort()
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            restart.restart(port, journal, ADMITTED_RESTART, "web-manual")
        self.assertEqual(port.restarts, 1)
        self.assertEqual(journal.load()["phase"], "lua_restart_incomplete")
        self.assertFalse(restart.release_permitted())

    def test_missing_admission_refuses_every_mutating_tool(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")
        with self.assertRaisesRegex(RuntimeError, "admission"):
            transition.transition(FakeTransitionPort(), journal, "to-web-manual",
                                  dict(ADMITTED_TRANSITION, owner_down_admitted=False), "boot")
        journal.save({"phase": "parameters_confirmed"})
        with self.assertRaisesRegex(RuntimeError, "admission"):
            restart.restart(object(), journal, dict(ADMITTED_RESTART, lua_restart_admitted=False),
                            "web-manual")
        journal.save({"phase": "lua_restart_confirmed", "profile": "web-manual"})
        flags = {name: True for name in active.ADMISSION}
        flags["active_profile_admitted"] = False
        with self.assertRaisesRegex(RuntimeError, "admission"):
            active.observe(object(), journal, flags, "web-manual")

    def test_wrong_active_profile_and_not_ready_stay_unconfirmed(self):
        wrong = active.confirm("web-manual", _observation("APPLY_ONLY"))
        self.assertFalse(wrong["confirmed"])
        not_ready = active.confirm("web-manual", _observation(messages=[{
            "text": "UGVB_PROFILE WEB_MANUAL NOT_READY 1200",
            "received_at": 10.2,
            "session": "current",
        }]))
        self.assertFalse(not_ready["confirmed"])
        self.assertEqual(not_ready["reason"], "Lua initialization failure")
        self.assertFalse(wrong["release_permitted"])
        self.assertFalse(not_ready["release_permitted"])

    def test_telemetry_loss_and_lua_error_stay_unconfirmed(self):
        timeout = active.confirm("web-manual", _observation(timeout=True, messages=[]))
        self.assertEqual(timeout["reason"], "restart timeout")
        error = active.confirm("web-manual", _observation(lua_error="Lua: ugv_brake.lua"))
        self.assertEqual(error["reason"], "Lua initialization failure")
        self.assertFalse(timeout["retry"])
        self.assertFalse(error["retry"])

    def test_launcher_keeps_inhibit_hold_only_and_stage_b_selector(self):
        source = Path(launcher.__file__).read_text(encoding="utf-8")
        self.assertIn("--brake-hold-only", source)
        self.assertIn("--externalnav-observe-only", source)
        self.assertIn("VESC_ISOLATED_WEB_MANUAL", source)
        self.assertNotIn("--web-arm-boot-id", source)
        self.assertNotIn("--externalnav-tx", source)
        self.assertNotIn("BRAKE_SERVICE_REQUIRED", source)

    def test_observability_candidate_does_not_change_pwm_call_count(self):
        accepted = (ROOT / "DAY 31" / "patches" / "web-manual-service" / "payload" / "pixhawk" / "ugv_brake.lua")
        candidate = DAY41 / "candidate" / "ugv_brake.lua"
        accepted_text = accepted.read_text(encoding="utf-8")
        candidate_text = candidate.read_text(encoding="utf-8")
        self.assertEqual(accepted_text.count("set_output_pwm"), candidate_text.count("set_output_pwm"))
        self.assertIn("gcs:send_text", candidate_text)
        self.assertNotIn("UGVB_PROFILE", accepted_text)
        self.assertEqual(hashlib.sha256(accepted.read_bytes()).hexdigest(),
                         "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7")
        self.assertEqual(hashlib.sha256(candidate.read_bytes()).hexdigest(),
                         "9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9")


class FreshnessAcceptanceTests(unittest.TestCase):
    def test_delayed_previous_session_text_must_not_confirm(self):
        """Local receive time after window open is not Lua-session identity."""
        delayed = _observation(messages=[{
            "text": "UGVB_PROFILE WEB_MANUAL 50",
            "received_at": 10.2,
            "session": "current",
        }])
        result = active.confirm("web-manual", delayed)
        self.assertFalse(result["confirmed"],
                         "delayed previous-session STATUSTEXT must not confirm the branch")
        self.assertEqual(result["status"], "ACTIVE_PROFILE_UNCONFIRMED")

    def test_lua_millis_must_be_bound_to_the_new_session(self):
        parsed = active.parse_profile_text("UGVB_PROFILE WEB_MANUAL 50")
        self.assertEqual(parsed["millis"], 50)
        result = active.confirm("web-manual", _observation(messages=[{
            "text": "UGVB_PROFILE WEB_MANUAL 50",
            "received_at": 10.2,
            "session": "current",
        }]))
        self.assertFalse(result["confirmed"],
                         "confirm() must not ignore Lua millis as session evidence")

    def test_live_observation_must_not_hardcode_restart_or_session(self):
        source = Path(active.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"restart_confirmed": True', source)
        self.assertNotIn('"session": "current"', source)

    def test_duplicate_same_branch_from_unknown_session_must_not_confirm(self):
        result = active.confirm("web-manual", _observation(messages=[
            {"text": "UGVB_PROFILE WEB_MANUAL 900", "received_at": 10.15, "session": "current"},
            {"text": "UGVB_PROFILE WEB_MANUAL 1200", "received_at": 10.25, "session": "current"},
        ]))
        self.assertFalse(result["confirmed"],
                         "duplicate texts without a new-session token must not confirm")


class ConfirmationRigorTests(unittest.TestCase):
    def test_param_set_echo_must_be_discarded_before_fresh_read(self):
        source = Path(transition.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        set_fn = next(node for node in tree.body
                      if isinstance(node, ast.ClassDef) and node.name == "LivePort")
        method = next(node for node in set_fn.body
                      if isinstance(node, ast.FunctionDef) and node.name == "set_parameter")
        called = [n.attr for n in ast.walk(method)
                  if isinstance(n, ast.Attribute)]
        self.assertIn("param_set_send", called)
        self.assertIn("receive", called,
                      "LivePort.set_parameter must drain the PARAM_SET echo before return")

    def test_full_fc_readback_must_record_firmware_version(self):
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("flight_sw_version", source)

    def test_scripts_directory_must_reject_unexpected_lua(self):
        scripts = [
            ("F", "ugv_brake.lua", 14370),
            ("F", "unexpected.lua", 12),
            ("D", "modules", None),
        ]
        modules = [
            ("F", "rc_arbiter.lua", 2308),
            ("F", "web_manual_command.lua", 892),
        ]
        with self.assertRaises(RuntimeError):
            readback.require_brake_files(scripts, modules)

    def test_lua_restart_command_is_rover_472_stop_and_restart(self):
        self.assertEqual(restart.MAV_CMD_SCRIPTING, 42701)
        self.assertEqual(restart.SCRIPTING_RESTART, 3)
        self.assertTrue(restart.rover_472((4 << 24) | (7 << 16) | (2 << 8)))
        self.assertFalse(restart.rover_472((4 << 24) | (6 << 16) | (2 << 8)))
        source = Path(restart.__file__).read_text(encoding="utf-8")
        self.assertIn("command_long_send", source)
        self.assertNotIn("param_set_send", source)


if __name__ == "__main__":
    unittest.main()
