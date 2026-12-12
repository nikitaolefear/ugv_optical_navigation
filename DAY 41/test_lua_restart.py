"""Offline checks for the Lua restart procedure. No Pixhawk command is sent."""
from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lua_restart as restart
import web_manual_profile_transition as profile

ADMITTED = {name: True for name in restart.ADMISSION}
READY = {
    "firmware_472": True,
    "scr_enable": 1,
    "lua_matches": True,
    "scripts_present": True,
    "pwm": [999, 999],
    "profile_matches": True,
}


class FakePort:
    def __init__(self):
        self.evidence = dict(READY)
        self.after = dict(READY)
        self.result = {"ack": 0, "stopped": True, "restarted": True, "lua_error": None}
        self.restarts = 0
        self.timeout = False
        self.reads = 0
        self.boot_ms = 800

    def read_boot_time_ms(self):
        if self.timeout:
            raise TimeoutError("FC 1/1 response deadline")
        return self.boot_ms

    def read_restart_evidence(self, _profile):
        self.reads += 1
        if self.timeout:
            raise TimeoutError("FC 1/1 response deadline")
        return dict(self.evidence if self.reads == 1 else self.after)

    def restart_scripting(self):
        self.restarts += 1
        if self.timeout:
            raise TimeoutError("FC 1/1 response deadline")
        return dict(self.result)


class LuaRestartTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.journal = profile.Journal(Path(self.directory.name) / "intent.json")
        self.journal.save({"phase": "parameters_confirmed", "boot_id": "boot"})

    def tearDown(self):
        self.directory.cleanup()

    def test_restart_failure_does_not_retry(self):
        port = FakePort()
        port.result["ack"] = 4
        with self.assertRaisesRegex(RuntimeError, "not accepted"):
            restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.restarts, 1)
        self.assertEqual(self.journal.load()["phase"], "lua_restart_incomplete")
        with self.assertRaisesRegex(RuntimeError, "confirmed parameter window"):
            restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.restarts, 1)

    def test_timeout_stops_the_restart(self):
        port = FakePort()
        port.timeout = True
        with self.assertRaises(TimeoutError):
            restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.restarts, 0)

    def test_unconfirmed_active_profile(self):
        evidence = dict(READY, restart_confirmed=True, hold_rx="APPLY_ONLY")
        self.assertFalse(restart.confirm_active_profile("web-manual", evidence))
        evidence["hold_rx"] = None
        self.assertFalse(restart.confirm_active_profile("web-manual", evidence))
        evidence["prior_apply_only_receipt"] = True
        self.assertTrue(restart.confirm_active_profile("web-manual", evidence))
        evidence["restart_confirmed"] = False
        self.assertFalse(restart.confirm_active_profile("web-manual", evidence))
        self.assertFalse(restart.confirm_active_profile("hold-only", dict(READY, restart_confirmed=True, hold_rx=None)))

    def test_partial_transition_refuses_restart(self):
        self.journal.save({"phase": "service_confirmed", "boot_id": "boot"})
        port = FakePort()
        with self.assertRaisesRegex(RuntimeError, "confirmed parameter window"):
            restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.restarts, 0)

    def test_missing_admission_refuses(self):
        flags = dict(ADMITTED, lua_restart_admitted=False)
        port = FakePort()
        with self.assertRaisesRegex(RuntimeError, "admission"):
            restart.restart(port, self.journal, flags, "web-manual")
        self.assertEqual(port.restarts, 0)
        with patch("sys.argv", ["lua_restart.py", "web-manual"]):
            with self.assertRaises(SystemExit):
                restart.main()

    def test_missing_lua_script_refuses(self):
        port = FakePort()
        port.evidence["scripts_present"] = False
        port.evidence["lua_matches"] = False
        with self.assertRaisesRegex(RuntimeError, "Lua script"):
            restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.restarts, 0)

    def test_unconfirmed_brake_outputs_refuse(self):
        port = FakePort()
        port.evidence["pwm"] = [999, 1500]
        with self.assertRaisesRegex(RuntimeError, "Brake outputs"):
            restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(port.restarts, 0)
        flags = dict(ADMITTED, brakes_physically_clamped=False)
        with self.assertRaisesRegex(RuntimeError, "admission"):
            restart.restart(FakePort(), self.journal, flags, "web-manual")

    def test_successful_restart_leaves_profile_unconfirmed(self):
        port = FakePort()
        result = restart.restart(port, self.journal, ADMITTED, "web-manual")
        self.assertEqual(result["phase"], "lua_restart_confirmed")
        self.assertFalse(result["active_profile_confirmed"])
        self.assertFalse(result["release_permitted"])
        self.assertEqual(port.restarts, 1)
        self.assertEqual(self.journal.load()["restart_before_boot_ms"], 800)

    def test_hold_only_recovery_restart(self):
        self.journal.save({"phase": "hold_only_confirmed", "boot_id": "boot"})
        port = FakePort()
        result = restart.restart(port, self.journal, ADMITTED, "hold-only")
        self.assertEqual(result["profile"], "hold-only")
        self.assertTrue(restart.confirm_active_profile(
            "hold-only", dict(READY, restart_confirmed=True, hold_rx="APPLY_ONLY")))

    def test_firmware_and_no_traction(self):
        self.assertTrue(restart.rover_472((4 << 24) | (7 << 16) | (2 << 8) | 255))
        self.assertFalse(restart.rover_472((4 << 24) | (6 << 16) | (2 << 8) | 255))
        self.assertFalse(restart.traction_permitted())
        self.assertFalse(restart.release_permitted())
        source = Path(restart.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        calls = [node.func.attr for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        self.assertIn("command_long_send", calls)
        self.assertNotIn("param_set_send", calls)
        self.assertIn('parameter("SCR_ENABLE")', source)


if __name__ == "__main__":
    unittest.main()
