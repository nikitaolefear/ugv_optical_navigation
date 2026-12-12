"""Additional independent negative tests for DAY 41 final re-acceptance.

Candidate files are imported, not modified. No serial port is opened.
These tests state fail-closed criteria that the corrected package must meet.
"""
from __future__ import annotations

import ast
import hashlib
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

DAY41 = Path(__file__).resolve().parents[1]
ROOT = DAY41.parent
if str(DAY41) not in sys.path:
    sys.path.insert(0, str(DAY41))

import active_profile as active
import full_fc_readback as readback
import lua_restart as restart
import web_manual_profile_transition as transition

HOLD = {
    "UGVB_SERVICE": 0.0,
    "UGVB_APPLY_ONLY": 1.0,
    "UGVB_CH_APPLY": 999.0,
    "UGVB_CH_RELEASE": 2000.0,
    "RC_OPTIONS": 34.0,
    "SERVO5_FUNCTION": 94.0,
    "SERVO6_FUNCTION": 95.0,
}
SESSION = 1000
FLOOR = 800
FC_TIME = 1200
ROVER_472 = (4 << 24) | (7 << 16) | (2 << 8)


class ParamValue:
    def __init__(self, name, value, system=1, component=1):
        self.param_id = name
        self.param_value = value
        self._system = system
        self._component = component

    def get_type(self):
        return "PARAM_VALUE"

    def get_srcSystem(self):
        return self._system

    def get_srcComponent(self):
        return self._component


class FakeLink:
    def __init__(self):
        self.fd = 3
        self.deadline = time.monotonic() + 30
        self.operation_deadline = self.deadline
        self.heartbeat_at = time.monotonic()
        self.dialect = SimpleNamespace(MAVLink=lambda *_a, **_k: SimpleNamespace(robust_parsing=True))
        self.parser = self.dialect.MAVLink(None)
        self.inbox = []
        self.flushed = 0
        self.requests = []
        self.sets = []
        self.sender = SimpleNamespace(
            param_set_send=lambda *args, **_k: self.sets.append(args),
            param_request_read_send=lambda *args, **_k: self.requests.append(args),
        )

    def guard(self):
        return None

    def receive(self, match):
        while self.inbox:
            message = self.inbox.pop(0)
            if (message.get_srcSystem(), message.get_srcComponent()) != (1, 1):
                continue
            result = match(message)
            if result is not None:
                return result
        raise TimeoutError("FC 1/1 response deadline")

    def parameter(self, name):
        self.guard()
        self.sender.param_request_read_send(1, 1, name.encode("ascii"), -1)
        return self.receive(lambda message: readback.param_value(message, name))


def observation(branch="WEB_MANUAL", **changes):
    row = {
        "restart_confirmed": True,
        "window_opened": True,
        "window_opened_at": 10.0,
        "decided_at": 10.4,
        "session": SESSION,
        "session_floor_ms": FLOOR,
        "fc_time_boot_ms": FC_TIME,
        "timeout": False,
        "lua_error": None,
        "messages": [{
            "text": f"UGVB_PROFILE {branch} {SESSION} {FC_TIME}",
            "received_at": 10.2,
            "session": SESSION,
        }],
    }
    row.update(changes)
    return row


class ReadbackNegativeTests(unittest.TestCase):
    def test_readback_sha256_matches_the_pinned_candidate(self):
        digest = hashlib.sha256((DAY41 / "full_fc_readback.py").read_bytes()).hexdigest()
        self.assertEqual(digest, "41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918")

    def test_firmware_must_be_exact_rover_472(self):
        self.assertTrue(readback.firmware_ok(ROVER_472))
        self.assertFalse(readback.firmware_ok((4 << 24) | (7 << 16) | (1 << 8)))
        self.assertFalse(readback.firmware_ok((4 << 24) | (6 << 16) | (2 << 8)))
        self.assertFalse(readback.firmware_ok(None))
        self.assertFalse(readback.firmware_ok(4.72))
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("Firmware is not confirmed Rover 4.7.2", source)
        self.assertLess(source.index("firmware_ok"), source.index("FULL_FC_READBACK_PASS"))

    def test_extra_lua_in_scripts_and_modules_is_rejected(self):
        scripts = [("F", "ugv_brake.lua", 14370), ("D", "modules", None)]
        modules = [("F", "rc_arbiter.lua", 2308), ("F", "web_manual_command.lua", 892)]
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script"):
            readback.require_brake_files(scripts + [("F", "unexpected.lua", 12)], modules)
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua module"):
            readback.require_brake_files(scripts, modules + [("F", "extra.lua", 8)])

    def test_ftp_write_opcode_and_foreign_path_stay_rejected(self):
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, 6, path="/APM/scripts/ugv_brake.lua")
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, 7, path="/APM/scripts/ugv_brake.lua")
        with self.assertRaises(ValueError):
            readback.ftp_payload(1, readback.OPEN_RO, path="/APM/scripts/modules/extra.lua")
        source = Path(readback.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        calls = [node.func.attr for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        self.assertNotIn("param_set_send", calls)
        self.assertIn("param_request_read_send", calls)

    def test_source_identity_timeout_and_restore_remain(self):
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("(message.get_srcSystem(), message.get_srcComponent()) != (1, 1)", source)
        self.assertIn("Exclusive window lost", source)
        self.assertIn("HOLD heartbeat is stale", source)
        self.assertIn("FC 1/1 response deadline", source)
        self.assertIn("base.restore(recorder)", source)
        self.assertIn("OWNER_RESTORED", source)
        self.assertIn("POST_RESTORE_60S_PASS", source)
        self.assertLess(source.index("OWNER_RESTORED"), source.index("FULL_FC_READBACK_PASS"))
        readback.verify_pins()

    def test_hash_mismatch_fails_closed_before_pass(self):
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("Active FC Lua does not match the WEB MANUAL candidate", source)
        self.assertLess(source.index("matches_candidate"), source.index("FULL_FC_READBACK_PASS"))


class ParamSetEchoNegativeTests(unittest.TestCase):
    def _port(self, link):
        def flush(_fd, _mode):
            link.flushed += 1
            link.inbox.clear()

        fake = SimpleNamespace(tcflush=flush, TCIFLUSH=0)
        return transition.LivePort(readback, link), fake

    def test_delayed_and_duplicate_echo_are_drained_before_return(self):
        link = FakeLink()
        port, fake = self._port(link)
        with patch.dict(sys.modules, {"termios": fake}):
            link.inbox = [
                ParamValue("UGVB_SERVICE", 3.0),
                ParamValue("UGVB_SERVICE", 3.0),
            ]
            port.set_parameter("UGVB_SERVICE", 3.0)
        self.assertEqual(link.sets[0][2], b"UGVB_SERVICE")
        self.assertEqual(link.flushed, 1)
        self.assertEqual(link.inbox, [])
        self.assertEqual(link.requests, [])

    def test_missing_echo_is_ambiguous(self):
        link = FakeLink()
        port, fake = self._port(link)
        with patch.dict(sys.modules, {"termios": fake}):
            with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                port.set_parameter("UGVB_SERVICE", 3.0)

    def test_wrong_source_echo_does_not_count(self):
        link = FakeLink()
        port, fake = self._port(link)
        with patch.dict(sys.modules, {"termios": fake}):
            link.inbox = [
                ParamValue("UGVB_SERVICE", 3.0, 1, 2),
                ParamValue("UGVB_SERVICE", 3.0, 255, 1),
            ]
            with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                port.set_parameter("UGVB_SERVICE", 3.0)

    def test_stale_param_value_cannot_confirm_the_write(self):
        link = FakeLink()
        port, fake = self._port(link)
        with patch.dict(sys.modules, {"termios": fake}):
            link.inbox = [ParamValue("UGVB_SERVICE", 3.0)]
            original = port.set_parameter

            def after_drain(name, value):
                original(name, value)
                link.inbox = [
                    ParamValue("UGVB_SERVICE", 0.0),
                    ParamValue("UGVB_SERVICE", 3.0),
                ]

            port.set_parameter = after_drain
            with self.assertRaisesRegex(RuntimeError, "Readback did not confirm"):
                transition.confirm_write(port, "UGVB_SERVICE", 3.0, HOLD)
        self.assertGreaterEqual(len(link.requests), 2)

    def test_two_matching_reads_are_not_accepted_without_a_prior_drain(self):
        source = Path(transition.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        live = next(node for node in tree.body
                    if isinstance(node, ast.ClassDef) and node.name == "LivePort")
        method = next(node for node in live.body
                      if isinstance(node, ast.FunctionDef) and node.name == "set_parameter")
        called = [node.attr for node in ast.walk(method) if isinstance(node, ast.Attribute)]
        self.assertIn("param_set_send", called)
        self.assertIn("receive", called)
        self.assertIn("tcflush", called)
        confirm = next(node for node in tree.body
                       if isinstance(node, ast.FunctionDef) and node.name == "confirm_write")
        confirm_src = ast.get_source_segment(source, confirm)
        self.assertIn("set_parameter", confirm_src)
        self.assertIn("read_parameter", confirm_src)
        self.assertLess(confirm_src.index("set_parameter"), confirm_src.index("read_parameter"))

    def test_interrupted_drain_stops_the_write(self):
        link = FakeLink()
        port, fake = self._port(link)

        def interrupt(_match):
            raise OSError("FC serial EOF")

        link.receive = interrupt
        with patch.dict(sys.modules, {"termios": fake}):
            with self.assertRaises(OSError):
                port.set_parameter("UGVB_SERVICE", 3.0)

    def test_interrupted_transition_leaves_journal_incomplete(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")

        class Port:
            def __init__(self):
                self.params = dict(HOLD)
                self.sets = []

            def snapshot(self):
                return dict(self.params)

            def wait_hold_lease(self):
                return None

            def read_parameter(self, name):
                return self.params[name]

            def read_parameters(self):
                return dict(self.params)

            def read_evidence(self):
                return {"parameters": dict(self.params), "lua_matches": True}

            def set_parameter(self, name, value):
                self.sets.append((name, value))
                if name == "UGVB_APPLY_ONLY":
                    raise OSError("FC serial EOF")
                self.params[name] = value

        port = Port()
        flags = {name: True for name in transition.ADMISSION}
        with self.assertRaises(OSError):
            transition.transition(port, journal, "to-web-manual", flags, "boot")
        self.assertEqual(journal.load()["phase"], "incomplete")
        self.assertFalse(transition.release_permitted(journal.load()))
        with self.assertRaisesRegex(RuntimeError, "Unfinished"):
            transition.transition(port, journal, "to-web-manual", flags, "boot")


class SessionIdentityNegativeTests(unittest.TestCase):
    def test_command_ack_is_not_restart_or_session_proof(self):
        result = active.confirm("web-manual", observation(
            restart_confirmed=False, command_ack=0, messages=[]))
        self.assertFalse(result["confirmed"])
        source = Path(active.__file__).read_text(encoding="utf-8")
        self.assertIn("COMMAND_ACK is ignored", source)
        restart_source = Path(restart.__file__).read_text(encoding="utf-8")
        self.assertIn("Scripting: stopped", restart_source)
        self.assertIn("Scripting: restarted", restart_source)

    def test_old_session_still_publishing_after_ack_is_stale(self):
        old = 50
        result = active.confirm("web-manual", observation(
            session=old,
            messages=[{
                "text": f"UGVB_PROFILE WEB_MANUAL {old} {FC_TIME}",
                "received_at": 10.2,
                "session": old,
            }]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "stale profile evidence")

    def test_delayed_previous_session_message_is_stale(self):
        result = active.confirm("web-manual", observation(messages=[{
            "text": f"UGVB_PROFILE WEB_MANUAL {SESSION} {FC_TIME}",
            "received_at": 9.9,
            "session": SESSION,
        }]))
        self.assertFalse(result["confirmed"])
        self.assertEqual(result["reason"], "stale profile evidence")

    def test_missing_restart_floor_stays_blocked(self):
        result = active.confirm("web-manual", observation(session_floor_ms=None))
        self.assertFalse(result["confirmed"])
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")
        journal.save({"phase": "lua_restart_confirmed", "profile": "web-manual"})

        class Port:
            def read_observation(self, _profile):
                return dict(observation(), candidate_matches=True, pwm=[999, 999])

        with self.assertRaisesRegex(RuntimeError, "stale profile evidence"):
            active.observe(Port(), journal, {name: True for name in active.ADMISSION}, "web-manual")
        self.assertEqual(journal.load()["phase"], "active_profile_unconfirmed")

    def test_clock_reset_or_wraparound_stays_blocked(self):
        wrapped = active.confirm("web-manual", observation(
            session=100,
            session_floor_ms=4294967000,
            fc_time_boot_ms=200,
            messages=[{
                "text": "UGVB_PROFILE WEB_MANUAL 100 200",
                "received_at": 10.2,
                "session": 100,
            }]))
        self.assertFalse(wrapped["confirmed"])
        reset = active.confirm("web-manual", observation(fc_time_boot_ms=None))
        self.assertFalse(reset["confirmed"])
        millis_before_token = active.confirm("web-manual", observation(messages=[{
            "text": f"UGVB_PROFILE WEB_MANUAL {SESSION} 10",
            "received_at": 10.2,
            "session": SESSION,
        }]))
        self.assertFalse(millis_before_token["confirmed"])

    def test_partial_initialization_and_telemetry_loss_stay_unconfirmed(self):
        partial = active.confirm("web-manual", observation(messages=[{
            "text": f"UGVB_PROFILE WEB_MANUAL NOT_READY {SESSION} {FC_TIME}",
            "received_at": 10.2,
            "session": SESSION,
        }]))
        self.assertEqual(partial["reason"], "Lua initialization failure")
        lost = active.confirm("web-manual", observation(timeout=True, messages=[]))
        self.assertEqual(lost["reason"], "restart timeout")
        error = active.confirm("web-manual", observation(lua_error="Lua: ugv_brake.lua"))
        self.assertEqual(error["reason"], "Lua initialization failure")
        self.assertFalse(partial["release_permitted"])
        self.assertFalse(lost["retry"])

    def test_system_time_correlation_is_required(self):
        result = active.confirm("web-manual", observation(fc_time_boot_ms=FC_TIME + 5000))
        self.assertFalse(result["confirmed"])
        source = Path(active.__file__).read_text(encoding="utf-8")
        self.assertIn("SYSTEM_TIME", source)
        self.assertIn("time_boot_ms", source)
        self.assertIn("session_floor_ms", source)

    def test_lua_restart_records_floor_before_command_and_ack_alone_fails(self):
        source = Path(restart.__file__).read_text(encoding="utf-8")
        self.assertLess(source.index("read_boot_time_ms"), source.index("restart_scripting()"))
        self.assertIn("restart_before_boot_ms", source)

        class AckOnly:
            def read_boot_time_ms(self):
                return FLOOR

            def read_restart_evidence(self, _profile):
                return {
                    "firmware_472": True, "scr_enable": 1, "lua_matches": True,
                    "scripts_present": True, "pwm": [999, 999], "profile_matches": True,
                }

            def restart_scripting(self):
                return {"ack": 0, "stopped": False, "restarted": False, "lua_error": None}

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")
        journal.save({"phase": "parameters_confirmed", "boot_id": "boot"})
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            restart.restart(AckOnly(), journal, {name: True for name in restart.ADMISSION},
                            "web-manual")
        self.assertEqual(journal.load()["phase"], "lua_restart_incomplete")

    def test_missing_system_time_leaves_active_profile_blocked(self):
        class Port:
            def read_boot_time_ms(self):
                raise TimeoutError("no SYSTEM_TIME")

            def read_restart_evidence(self, _profile):
                return {
                    "firmware_472": True, "scr_enable": 1, "lua_matches": True,
                    "scripts_present": True, "pwm": [999, 999], "profile_matches": True,
                }

            def restart_scripting(self):
                return {"ack": 0, "stopped": True, "restarted": True, "lua_error": None}

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        journal = transition.Journal(Path(directory.name) / "intent.json")
        journal.save({"phase": "parameters_confirmed", "boot_id": "boot"})
        result = restart.restart(Port(), journal, {name: True for name in restart.ADMISSION},
                                 "web-manual")
        self.assertEqual(result["phase"], "lua_restart_confirmed")
        self.assertIsNone(journal.load()["restart_before_boot_ms"])
        blocked = active.confirm("web-manual", observation(session_floor_ms=None))
        self.assertFalse(blocked["confirmed"])

    def test_live_observation_does_not_hardcode_session_or_restart(self):
        source = Path(active.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"restart_confirmed": True', source)
        self.assertNotIn('"session": "current"', source)
        self.assertIn("restart_before_boot_ms", source)
        self.assertIn("tcflush", source)


class PackageIntegrityNegativeTests(unittest.TestCase):
    def test_package_sha256sums_and_readback_pin(self):
        sums = (DAY41 / "SHA256SUMS").read_bytes()
        self.assertEqual(hashlib.sha256(sums).hexdigest(),
                         "34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb")
        listed = 0
        for line in sums.decode("utf-8").splitlines():
            digest, name = line.split(None, 1)
            actual = hashlib.sha256((DAY41 / name).read_bytes()).hexdigest()
            self.assertEqual(actual, digest, name)
            listed += 1
        self.assertEqual(listed, 23)

    def test_historical_independent_artifacts_are_unchanged(self):
        files = {
            "WEB-MANUAL-INDEPENDENT-ACCEPTANCE.md":
                "fef1bbdbe6b10ba0d66dbb5875c8f4caeeb6598f6e9cb81789ef972b160859f1",
            "independent-acceptance/test_independent_negative_acceptance.py":
                "c0f081cfa8f93b0d7f0b459c4f47344794e966fd5c97e77f678257aa6dae7e0d",
            "independent-acceptance/INDEPENDENT-TESTS.log":
                "12ba6d3ed301ff9b3b6fc701540e6e9f849261fda6275f36f47f7e01bc60c035",
            "independent-acceptance/ORIGINAL-43-TESTS.log":
                "7444cba338ad551d4894282896a1905d729f46a32f0e7cd06b77001dc846b3a2",
        }
        for name, expected in files.items():
            digest = hashlib.sha256((DAY41 / name).read_bytes()).hexdigest()
            self.assertEqual(digest, expected, name)

    def test_stage_b_and_launcher_pins(self):
        runner = (ROOT / "DAY 37" / "stage-d64" / "bundle" / "original" / "owner" /
                  "owner" / "stop_latch_test" / "hold_runner.py")
        self.assertEqual(hashlib.sha256(runner.read_bytes()).hexdigest(),
                         "ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488")
        ipc = ROOT / "DAY 31" / "patches" / "stale-socket" / "ipc.py"
        self.assertEqual(hashlib.sha256(ipc.read_bytes()).hexdigest(),
                         "c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf")
        launcher = hashlib.sha256((DAY41 / "start_web_manual.py").read_bytes()).hexdigest()
        self.assertEqual(launcher, "bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9")
        production = (ROOT / "DAY 31" / "hold-only-recovery" / "start_hold_only.py").read_text(
            encoding="utf-8")
        self.assertNotIn("isolated-brake-cycle", production)


if __name__ == "__main__":
    unittest.main()
