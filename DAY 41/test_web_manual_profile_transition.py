"""Offline checks for the WEB MANUAL profile transition. No Pixhawk is opened."""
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

import full_fc_readback as readback
import start_web_manual as launcher
import web_manual_profile_transition as transition

ROOT = Path(__file__).resolve().parents[1]
STAGE_B_RUNNER = ROOT / "DAY 37" / "stage-d64" / "bundle" / "original" / "owner" / "owner" / "stop_latch_test" / "hold_runner.py"
HOLD = {
    "UGVB_SERVICE": 0.0,
    "UGVB_APPLY_ONLY": 1.0,
    "UGVB_CH_APPLY": 999.0,
    "UGVB_CH_RELEASE": 2000.0,
    "RC_OPTIONS": 34.0,
    "SERVO5_FUNCTION": 94.0,
    "SERVO6_FUNCTION": 95.0,
}
ADMITTED = {name: True for name in transition.ADMISSION}


class FakePort:
    def __init__(self, params=None, lua_matches=True):
        self.params = dict(params or HOLD)
        self.lua_matches = lua_matches
        self.sets = []
        self.fail_on = None
        self.fail_read = None
        self.lost = False
        self.timeout = False
        self.source = (1, 1)
        self.lease_waits = 0

    def snapshot(self):
        return dict(self.params)

    def wait_hold_lease(self):
        self.lease_waits += 1

    def _guard(self):
        if self.lost:
            raise OSError("FC serial EOF")
        if self.timeout:
            raise TimeoutError("FC 1/1 response deadline")
        if not transition.from_fc(*self.source):
            raise RuntimeError("FC source identity mismatch")

    def read_parameter(self, name):
        self._guard()
        if self.fail_read == name:
            raise RuntimeError(f"Readback did not confirm {name}")
        return self.params[name]

    def read_parameters(self):
        self._guard()
        return dict(self.params)

    def read_evidence(self):
        self._guard()
        return {"parameters": dict(self.params), "lua_matches": self.lua_matches}

    def set_parameter(self, name, value):
        self._guard()
        self.sets.append((name, value))
        if self.fail_on == name:
            raise TimeoutError("FC serial write deadline")
        self.params[name] = value


class EchoThenStalePort(FakePort):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.echo = None

    def set_parameter(self, name, value):
        self._guard()
        self.sets.append((name, value))
        if self.fail_on == name:
            raise TimeoutError("FC serial write deadline")
        self.echo = value

    def read_parameter(self, name):
        self._guard()
        if self.fail_read == name:
            raise RuntimeError(f"Readback did not confirm {name}")
        if self.echo is not None:
            echoed = self.echo
            self.echo = None
            return echoed
        return self.params[name]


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
        self.sender = SimpleNamespace(param_set_send=lambda *_a, **_k: None)

    def guard(self):
        pass

    def receive(self, match):
        while self.inbox:
            message = self.inbox.pop(0)
            if (message.get_srcSystem(), message.get_srcComponent()) != (1, 1):
                continue
            result = match(message)
            if result is not None:
                return result
        raise TimeoutError("FC 1/1 response deadline")


class ProfileTransitionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.journal = transition.Journal(Path(self.directory.name) / "intent.json")

    def tearDown(self):
        self.directory.cleanup()

    def test_lua_hash_mismatch_refuses_before_write(self):
        port = FakePort(lua_matches=False)
        with self.assertRaisesRegex(RuntimeError, "Lua"):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [])

    def test_parameter_mismatch_refuses_before_write(self):
        port = FakePort(dict(HOLD, UGVB_CH_APPLY=1000.0))
        with self.assertRaisesRegex(RuntimeError, "HOLD-only profile mismatch"):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [])

    def test_missing_admission_refuses(self):
        flags = dict(ADMITTED, brakes_physically_clamped=False)
        port = FakePort()
        with self.assertRaisesRegex(RuntimeError, "admission"):
            transition.transition(port, self.journal, "to-web-manual", flags, "boot")
        self.assertEqual(port.sets, [])
        with patch("sys.argv", ["web_manual_profile_transition.py", "to-web-manual"]):
            with self.assertRaises(SystemExit):
                transition.main()

    def test_partial_transition_does_not_retry(self):
        port = FakePort()
        port.fail_on = "UGVB_APPLY_ONLY"
        with self.assertRaises(TimeoutError):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)])
        self.assertEqual(self.journal.load()["phase"], "incomplete")
        self.assertFalse(transition.release_permitted(self.journal.load()))
        with self.assertRaisesRegex(RuntimeError, "Unfinished"):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(len(port.sets), 2)

    def test_timeout_stops_the_window(self):
        port = FakePort()
        port.timeout = True
        with self.assertRaises(TimeoutError):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [])

    def test_source_identity_mismatch(self):
        port = FakePort()
        port.source = (1, 2)
        with self.assertRaisesRegex(RuntimeError, "source identity"):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        with patch.object(transition, "READBACK_PIN", "0" * 64):
            with self.assertRaisesRegex(RuntimeError, "Source identity mismatch"):
                transition.readback_module()

    def test_serial_loss_stops_before_the_second_write(self):
        port = FakePort()
        original = port.set_parameter

        def lose_after_service(name, value):
            original(name, value)
            if name == "UGVB_SERVICE":
                port.lost = True

        port.set_parameter = lose_after_service
        with self.assertRaises(OSError):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [("UGVB_SERVICE", 3.0)])
        self.assertEqual(self.journal.load()["phase"], "incomplete")

    def test_unconfirmed_readback_is_not_accepted(self):
        port = FakePort()
        port.fail_read = "UGVB_SERVICE"
        with self.assertRaisesRegex(RuntimeError, "Readback did not confirm"):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [("UGVB_SERVICE", 3.0)])
        self.assertEqual(self.journal.load()["phase"], "incomplete")

    def test_release_stays_forbidden(self):
        port = FakePort()
        result = transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(result["phase"], "parameters_confirmed")
        self.assertEqual(port.sets, [("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)])
        self.assertEqual(port.lease_waits, 1)
        self.assertFalse(transition.release_permitted(self.journal.load()))
        source = Path(transition.__file__).read_text(encoding="utf-8")
        self.assertNotIn("BRAKE_RELEASE", source)
        self.assertNotIn("named_value", source)

    def test_hold_only_return_writes_apply_only_first(self):
        port = FakePort()
        transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        port.sets.clear()
        result = transition.transition(port, self.journal, "to-hold-only", ADMITTED, "boot")
        self.assertEqual(port.sets, [("UGVB_APPLY_ONLY", 1.0), ("UGVB_SERVICE", 0.0)])
        self.assertEqual(result["phase"], "hold_only_confirmed")
        self.assertEqual(port.params["UGVB_SERVICE"], 0.0)
        self.assertEqual(port.params["UGVB_APPLY_ONLY"], 1.0)
        self.assertTrue(result["lua_restart_required"])

    def test_recovery_returns_a_partial_profile(self):
        port = FakePort(dict(HOLD, UGVB_SERVICE=3.0))
        self.journal.save({"phase": "incomplete", "boot_id": "boot", "parameters": port.params})
        result = transition.transition(port, self.journal, "recover-hold-only", ADMITTED, "boot")
        self.assertEqual(port.sets, [("UGVB_SERVICE", 0.0)])
        self.assertEqual(result["phase"], "hold_only_confirmed")

    def test_no_traction_permission(self):
        self.assertFalse(transition.traction_permitted())
        source = Path(transition.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        calls = [node.func.attr for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        for forbidden in ("command_long_send", "set_mode_send", "rc_channels_override_send"):
            self.assertNotIn(forbidden, calls)
        self.assertIn("param_set_send", calls)
        self.assertNotIn("SCR_ENABLE", source)

    def test_param_set_echo_must_be_drained_in_set_parameter(self):
        source = Path(transition.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        live = next(node for node in tree.body
                    if isinstance(node, ast.ClassDef) and node.name == "LivePort")
        method = next(node for node in live.body
                      if isinstance(node, ast.FunctionDef) and node.name == "set_parameter")
        called = [node.attr for node in ast.walk(method) if isinstance(node, ast.Attribute)]
        self.assertIn("param_set_send", called)
        self.assertIn("receive", called)

    def test_param_set_echo_is_not_independent_readback(self):
        port = EchoThenStalePort()
        with self.assertRaisesRegex(RuntimeError, "Readback did not confirm"):
            transition.transition(port, self.journal, "to-web-manual", ADMITTED, "boot")
        self.assertEqual(port.sets, [("UGVB_SERVICE", 3.0)])
        self.assertEqual(port.params["UGVB_SERVICE"], 0.0)
        self.assertEqual(self.journal.load()["phase"], "incomplete")

    def test_liveport_drains_echo_and_rejects_ambiguous_confirmation(self):
        link = FakeLink()
        port = transition.LivePort(readback, link)

        def flush(_fd, _mode):
            link.flushed += 1
            link.inbox.clear()

        fake_termios = SimpleNamespace(tcflush=flush, TCIFLUSH=0)
        with patch.dict(sys.modules, {"termios": fake_termios}):
            link.inbox = [ParamValue("UGVB_SERVICE", 3.0), ParamValue("UGVB_SERVICE", 3.0)]
            port.set_parameter("UGVB_SERVICE", 3.0)
            self.assertEqual(link.flushed, 1)
            self.assertEqual(link.inbox, [])

            link.inbox = [ParamValue("UGVB_SERVICE", 3.0, system=1, component=2)]
            with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                port.set_parameter("UGVB_SERVICE", 3.0)

            link.inbox = [ParamValue("UGVB_APPLY_ONLY", 1.0)]
            with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                port.set_parameter("UGVB_SERVICE", 3.0)

            link.inbox = []
            with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                port.set_parameter("UGVB_SERVICE", 3.0)

            interrupted = FakeLink()
            interrupted.inbox = [ParamValue("UGVB_SERVICE", 3.0)]
            broken = transition.LivePort(readback, interrupted)

            def interrupt(_match):
                raise OSError("FC serial EOF")

            interrupted.receive = interrupt
            with self.assertRaises(OSError):
                broken.set_parameter("UGVB_SERVICE", 3.0)


class LauncherAcceptanceTests(unittest.TestCase):
    def test_launcher_pin_and_stage_b_selector(self):
        digest = hashlib.sha256((ROOT / "DAY 41" / "start_web_manual.py").read_bytes()).hexdigest()
        self.assertEqual(digest, "bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9")
        runner = STAGE_B_RUNNER.read_bytes()
        self.assertEqual(hashlib.sha256(runner).hexdigest(),
                         "ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488")
        text = runner.decode("utf-8")
        self.assertIn("VESC_ISOLATED_WEB_MANUAL", text)
        self.assertIn("--functional-brake-boot-id", text)
        self.assertIn("Brake HOLD-only requires the functional owner and passive observations", text)
        boot = "bb644826-93ac-4107-9403-bb0d58db7583"
        fake_boot = type("Boot", (), {"read_text": lambda self, encoding: boot})()
        with patch.object(launcher, "check_inhibit"), patch.object(launcher, "BOOT_ID", fake_boot):
            command = launcher.owner_command(1000, 1001)
        self.assertEqual(command[command.index("--isolated-brake-cycle") + 1], "VESC_ISOLATED_WEB_MANUAL")
        self.assertEqual(command[command.index("--functional-brake-boot-id") + 1], boot)
        self.assertIn("--brake-hold-only", command)
        self.assertIn("--observe-brake-pwm", command)
        self.assertIn("--externalnav-observe-only", command)

    def test_drop_in_changes_only_the_launcher(self):
        hold = (ROOT / "DAY 31" / "hold-only-recovery" / "zzzz-day30-4e59f5a.conf").read_text(encoding="utf-8")
        candidate = (ROOT / "DAY 41" / "zzzz-day41-web-manual.conf").read_text(encoding="utf-8")
        self.assertEqual(hold.replace("start_hold_only.py", "start_web_manual.py"), candidate)
        production = (ROOT / "DAY 31" / "hold-only-recovery" / "start_hold_only.py").read_text(encoding="utf-8")
        self.assertNotIn("isolated-brake-cycle", production)


if __name__ == "__main__":
    unittest.main()
