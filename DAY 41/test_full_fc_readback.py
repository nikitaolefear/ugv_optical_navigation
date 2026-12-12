"""Offline checks for the full FC readback and the WEB MANUAL launcher candidate."""
from __future__ import annotations

import ast
import hashlib
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import full_fc_readback as readback
import start_web_manual as launcher

ROOT = Path(__file__).resolve().parents[1]


class Heartbeat:
    def __init__(self, mode=4, armed=False):
        self.custom_mode = mode
        self.base_mode = 128 if armed else 0


class Param:
    def __init__(self, name, value, kind="PARAM_VALUE"):
        self.param_id = name
        self.param_value = value
        self._kind = kind

    def get_type(self):
        return self._kind


class FullReadbackTests(unittest.TestCase):
    def test_seven_parameters_and_profiles(self):
        self.assertEqual(readback.PARAMS, (
            "UGVB_SERVICE", "UGVB_APPLY_ONLY", "UGVB_CH_APPLY", "UGVB_CH_RELEASE",
            "RC_OPTIONS", "SERVO5_FUNCTION", "SERVO6_FUNCTION",
        ))
        hold = dict(readback.HOLD_ONLY, RC_OPTIONS=34.0)
        self.assertEqual(readback.hold_only_errors(hold), [])
        self.assertIn("UGVB_SERVICE_NOT_WEB_MANUAL", readback.web_manual_errors(hold))
        manual = dict(readback.WEB_MANUAL, RC_OPTIONS=34.0)
        self.assertEqual(readback.web_manual_errors(manual), [])
        self.assertTrue(readback.hold_only_errors(manual))

    def test_source_and_value_gates(self):
        self.assertEqual(readback.param_value(Param("UGVB_SERVICE", 0.0), "UGVB_SERVICE"), 0.0)
        self.assertIsNone(readback.param_value(Param("UGVB_SERVICE", 0.0), "UGVB_APPLY_ONLY"))
        self.assertIsNone(readback.param_value(Param("UGVB_SERVICE", float("nan")), "UGVB_SERVICE"))
        readback.heartbeat_ok(Heartbeat(), 128)
        with self.assertRaises(RuntimeError):
            readback.heartbeat_ok(Heartbeat(mode=0), 128)
        with self.assertRaises(RuntimeError):
            readback.heartbeat_ok(Heartbeat(armed=True), 128)

    def test_ftp_is_read_only_and_confined(self):
        payload = readback.ftp_payload(4, readback.LIST, path="/APM/scripts")
        self.assertEqual(payload[3], readback.LIST)
        with self.assertRaises(ValueError):
            readback.ftp_payload(4, 6, path="/APM/scripts/ugv_brake.lua")
        with self.assertRaises(ValueError):
            readback.ftp_payload(4, readback.OPEN_RO, path="/APM/scripts/other.lua")
        page = b"Fugv_brake.lua\t14370\0Dmodules\0"
        self.assertEqual(readback.parse_directory(page)[0], ("F", "ugv_brake.lua", 14370))
        with self.assertRaises(RuntimeError):
            readback.parse_directory(b"Xbad\0")
        scripts = [("F", "ugv_brake.lua", 14370), ("D", "modules", None)]
        modules = [("F", "rc_arbiter.lua", 2308), ("F", "web_manual_command.lua", 892)]
        self.assertEqual(readback.require_brake_files(scripts, modules)["ugv_brake.lua"], 14370)
        with self.assertRaises(RuntimeError):
            readback.require_brake_files(scripts + [("F", "ugv_brake.lua", 1)], modules)
        with self.assertRaisesRegex(RuntimeError, "Unexpected Lua script"):
            readback.require_brake_files(scripts + [("F", "unexpected.lua", 12)], modules)
        source = Path(readback.__file__).read_text(encoding="utf-8")
        self.assertIn("flight_sw_version", source)
        self.assertTrue(readback.firmware_ok((4 << 24) | (7 << 16) | (2 << 8)))
        self.assertFalse(readback.firmware_ok((4 << 24) | (6 << 16) | (2 << 8)))
        self.assertFalse(readback.firmware_ok(None))

    def test_pins_and_no_parameter_write(self):
        readback.verify_pins()
        source = Path(readback.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        calls = [node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)]
        self.assertNotIn("param_set_send", calls)
        self.assertNotIn("param_set", source)
        self.assertIn("param_request_read_send", calls)
        local = (ROOT / "DAY 31" / "patches" / "web-manual-service" / "payload" / "pixhawk" / "ugv_brake.lua").read_bytes()
        self.assertEqual(hashlib.sha256(local).hexdigest(), readback.FILES["/APM/scripts/ugv_brake.lua"])

    def test_admission_is_required(self):
        with patch("sys.argv", ["full_fc_readback.py"]):
            with self.assertRaises(SystemExit):
                readback.main()


class LauncherTests(unittest.TestCase):
    def test_candidate_adds_only_the_existing_selector(self):
        boot = "bb644826-93ac-4107-9403-bb0d58db7583"
        fake_boot = SimpleNamespace(read_text=lambda encoding: boot)
        with patch.object(launcher, "check_inhibit"), patch.object(launcher, "BOOT_ID", fake_boot):
            command = launcher.owner_command(1000, 1001)
        self.assertIn("--brake-hold-only", command)
        self.assertIn("--externalnav-observe-only", command)
        self.assertEqual(command[command.index("--isolated-brake-cycle") + 1], "VESC_ISOLATED_WEB_MANUAL")
        self.assertEqual(command[command.index("--functional-brake-boot-id") + 1], boot)
        for forbidden in ("--web-arm-boot-id", "--externalnav-tx", "--first-run-auto-bench"):
            self.assertNotIn(forbidden, command)

    def test_missing_inhibit_refuses(self):
        with patch.object(launcher, "check_inhibit", side_effect=ValueError("inhibit")):
            with self.assertRaises(ValueError):
                launcher.owner_command(1000, 1001)

    def test_production_launcher_stays_hold_only(self):
        source = (ROOT / "DAY 31" / "hold-only-recovery" / "start_hold_only.py").read_text(encoding="utf-8")
        self.assertNotIn("isolated-brake-cycle", source)
        self.assertIn("--brake-hold-only", source)


if __name__ == "__main__":
    unittest.main()
