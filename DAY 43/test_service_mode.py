"""Offline tests for DAY43 SERVICE MODE (no SSH/live)."""
from __future__ import annotations

import math
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
import sys

sys.path.insert(0, str(HERE / "drive_setup" / "candidate"))
from bench_motor_test import BenchMotorTest  # noqa: E402
from service_mode import DUTY_ABORT, MT_MAX_S, MT_WIRE, ServiceMode  # noqa: E402

LUA = HERE / "lua_consumer" / "ugv_brake_service3.lua"


class FakeBench(BenchMotorTest):
    pass


class ServiceModeTests(unittest.TestCase):
    def setUp(self):
        self.mt = FakeBench()
        self.prod = mock.Mock()
        self.prod.web_brake.return_value = {"state": "REQUESTED"}
        self.svc = ServiceMode(
            boot_id="boot-test",
            bench_mt=self.mt,
            production=self.prod,
            inhibit_file=None,
        )

    def test_boot_inactive(self):
        st = self.svc.status()
        self.assertFalse(st["service_mode"])
        self.assertFalse(st["bench_enabled"])
        self.assertFalse(st["suppress_cutoff_tx"])

    def test_enter_exit_without_param_set(self):
        ent = self.svc.enter()
        self.assertTrue(ent["ok"])
        self.assertTrue(self.svc.active)
        self.assertTrue(self.mt.enabled)
        ex = self.svc.exit()
        self.assertTrue(ex["ok"])
        self.assertFalse(self.svc.active)
        self.assertFalse(self.mt.enabled)
        self.prod.web_brake.assert_called()
        args = self.prod.web_brake.call_args[0]
        self.assertEqual(args[0], "BRAKE_APPLY")

    def test_motor_test_requires_enter(self):
        r = self.svc.request_motor_test("C", 5, 1)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "SERVICE_MODE_INACTIVE")

    def test_motor_test_opens_timed_window(self):
        self.svc.enter()
        r = self.svc.request_motor_test("C", 10, 2)
        self.assertTrue(r["ok"])
        self.assertTrue(self.svc.suppress_cutoff_tx())
        self.assertEqual(self.svc.mt_motor, "C")
        self.assertLessEqual(r.get("pending", {}).get("duration_s", 2), MT_MAX_S)

    def test_stop_clears_window_and_resumes_cutoff(self):
        self.svc.enter()
        self.svc.request_motor_test("D", 5, 3)
        self.assertTrue(self.svc.suppress_cutoff_tx())
        self.svc.stop_test("STOP_TEST")
        self.assertFalse(self.svc.suppress_cutoff_tx())
        self.assertIsNone(self.svc.mt_until)

    def test_emergency_exits_service(self):
        self.svc.enter()
        self.svc.request_motor_test("C", 5, 1)
        self.svc.note_release("rid-1")
        self.svc.emergency_stop("GPIO_PRESSED")
        self.assertFalse(self.svc.active)
        self.assertFalse(self.svc.suppress_cutoff_tx())
        self.assertIsNone(self.svc.release_request_id)

    def test_owner_auto_keep_while_service_release(self):
        self.svc.enter()
        self.svc.note_release("rid-keep", actor_id=43, actor="day43-bench")
        self.assertTrue(self.svc.status()["release_keep_active"])
        self.prod.web_brake.return_value = {"state": "REQUESTED"}
        r1 = self.svc.tick_release_keep()
        self.assertTrue(r1.get("keep"))
        self.prod.web_brake.assert_called()
        args = self.prod.web_brake.call_args[0]
        self.assertEqual(args[0], "BRAKE_WEB_KEEP")
        self.assertEqual(args[3], "rid-keep")
        # Throttled within KEEP_PERIOD_S
        r2 = self.svc.tick_release_keep()
        self.assertTrue(r2.get("throttled"))
        self.svc.note_apply()
        self.assertFalse(self.svc.status()["release_keep_active"])
        self.svc.exit()
        self.assertIsNone(self.svc.release_request_id)

    def test_duration_limit(self):
        self.svc.enter()
        r = self.svc.request_motor_test("C", 5, 9)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "DURATION_LIMIT")

    def test_throttle_limit(self):
        self.svc.enter()
        r = self.svc.request_motor_test("C", 20, 1)
        self.assertFalse(r["ok"])
        self.assertEqual(r["reason"], "THROTTLE_LIMIT")

    def test_duty_abort_constant(self):
        self.assertEqual(DUTY_ABORT, 0.02)
        self.assertEqual(self.mt.MAX_ABS_DUTY, 0.02)
        self.assertEqual(self.mt.MAX_THROTTLE_PCT, 15.0)
        self.assertEqual(self.mt.MAX_DURATION_S, 5.0)

    def test_mt_wire_name(self):
        self.assertEqual(MT_WIRE, b"UGVSRVMT01")
        self.assertEqual(len(MT_WIRE), 10)

    def test_lua_has_mt_permit_and_stop_priority(self):
        text = LUA.read_text(encoding="utf-8")
        self.assertIn('MT_WIRE = "UGVSRVMT01"', text)
        self.assertIn("mt_deadline", text)
        self.assertIn("clear_mt_permit", text)
        self.assertIn("stop_seen", text)
        self.assertIn("UGVSTOPC1", text)
        self.assertIn("hold_throttle", text)
        # STOP clears permit before allowing MT path.
        stop_idx = text.find("if stop_seen then")
        mt_idx = text.find("elseif (not apply) and mt_ms then")
        self.assertGreater(stop_idx, 0)
        self.assertGreater(mt_idx, stop_idx)
        self.assertIn("MT_MAX_MS = 5000", text)
        self.assertNotIn("require(", text.split("web_manual_update", 1)[-1][:200])

    def test_lua_mt_permit_does_not_call_disarm(self):
        """Rover 4.7.2: continuous arming:disarm() under timed permit fights DO_MOTOR_TEST."""
        text = LUA.read_text(encoding="utf-8")
        mt_idx = text.find("elseif (not apply) and mt_ms then")
        active_idx = text.find("elseif (not apply) and mt_permit_active(now) then")
        else_idx = text.find("else\n            -- Default fail-closed traction", mt_idx)
        self.assertGreater(mt_idx, 0)
        self.assertGreater(active_idx, mt_idx)
        self.assertGreater(else_idx, active_idx)
        mt_block = text[mt_idx:else_idx]
        # Ignore comments that document the disarm conflict.
        code_lines = [
            ln for ln in mt_block.splitlines()
            if not ln.lstrip().startswith("--")
        ]
        code = "\n".join(code_lines)
        self.assertNotIn("arming:disarm()", code)
        self.assertNotIn("hold_throttle()", code)
        self.assertNotIn("request_cutoff()", code)
        # STOP / default cutoff path still disarms outside the permit window.
        self.assertIn("arming:disarm()", text[text.find("local function request_cutoff()"):mt_idx])

    def test_lua_stop_clears_permit_before_mt_and_holds_zero(self):
        """STOP has priority: clear permit + cutoff + zero throttle; no MT auto-resume."""
        text = LUA.read_text(encoding="utf-8")
        stop_idx = text.find("if stop_seen then")
        mt_idx = text.find("elseif (not apply) and mt_ms then")
        self.assertGreater(stop_idx, 0)
        self.assertGreater(mt_idx, stop_idx)
        stop_block = text[stop_idx:mt_idx]
        self.assertIn("clear_mt_permit()", stop_block)
        self.assertIn("request_cutoff()", stop_block)
        self.assertIn("hold_throttle()", stop_block)
        # Mechanical RELEASE stays independent of UGVSTOPC1 (comment contract).
        self.assertIn("must NOT force", text)
        self.assertIn("WEB MANUAL RELEASE is independent", text)

    def test_lua_web_manual_and_zero_throttle_coexist_with_mt(self):
        """Motor Test permit must not break WEB MANUAL brakes or default zero throttle."""
        text = LUA.read_text(encoding="utf-8")
        self.assertIn("web_manual_update", text)
        self.assertIn('gate_packet(bytes, "UGVWEBMAN1")', text)
        # Service=3 never commands traction via the ELRS/Owner milliduty arbiter.
        self.assertIn("if service ~= 0 then return true end", text)
        # Outside permit window, fail-closed path zeros throttle.
        else_idx = text.find("else\n            -- Default fail-closed traction")
        end_idx = text.find("left = apply and la", else_idx)
        else_block = text[else_idx:end_idx]
        self.assertIn("clear_mt_permit()", else_block)
        self.assertIn("request_cutoff()", else_block)
        self.assertIn("hold_throttle()", else_block)
        # MT only while RELEASED (not apply) — no conflict with APPLY brake path.
        self.assertIn("elseif (not apply) and mt_ms then", text)
        self.assertIn("elseif (not apply) and mt_permit_active(now) then", text)

    def test_mt_timeout_and_stop_have_no_auto_resume(self):
        """Timed permit ends once; STOP/timeout do not reopen Motor Test."""
        self.svc.enter()
        opened = self.svc.request_motor_test("C", 5, 0.05)
        self.assertTrue(opened["ok"])
        time.sleep(0.07)
        st = self.svc.status()
        self.assertFalse(st["motor_test_active"])
        self.assertFalse(st["suppress_cutoff_tx"])
        self.assertIsNone(self.svc.mt_until)
        # Idle after timeout: window stays closed (no auto-resume).
        time.sleep(0.02)
        st_idle = self.svc.status()
        self.assertFalse(st_idle["motor_test_active"])
        self.assertIsNone(self.svc.mt_until)
        self.assertFalse(self.svc.suppress_cutoff_tx())
        # Explicit reopen still requires a new request (clear stale bench queue).
        self.mt._pending = None
        again = self.svc.request_motor_test("D", 5, 1)
        self.assertTrue(again["ok"])
        self.svc.stop_test("STOP_TEST")
        self.assertIsNone(self.svc.mt_until)
        self.assertFalse(self.svc.suppress_cutoff_tx())
        st2 = self.svc.status()
        self.assertFalse(st2["motor_test_active"])
        self.assertEqual(st2["last_stop_reason"], "STOP_TEST")
        # After STOP, still no spontaneous reopen.
        time.sleep(0.02)
        self.assertIsNone(self.svc.mt_until)
        self.assertFalse(self.svc.status()["motor_test_active"])


if __name__ == "__main__":
    unittest.main()
