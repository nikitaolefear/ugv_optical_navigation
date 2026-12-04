"""Offline: HMI disabled reasons, setup timing, HMI→Owner→Lua chain (no physical RELEASE)."""
from __future__ import annotations

import re
import unittest
from pathlib import Path
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from pymavlink.dialects.v20 import ardupilotmega as mav

from production_stop.bench_brake_link import BenchBrakeLink
from production_stop.owner_bridge import OwnerProductionStop


ROOT = Path(__file__).resolve().parent
PATCH = ROOT / "patches" / "web-hmi-timing-1827" / "payload"


class HmiTiming1827(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.pwm = 999
        self.throttle = 1500
        self.inhibit = True
        self.params = {
            "UGVB_SERVICE": {"value": 2},
            "UGVB_APPLY_ONLY": {"value": 0},
            "UGVB_CH_APPLY": {"value": 999},
            "UGVB_CH_RELEASE": {"value": 2000},
            "RCMAP_THROTTLE": {"value": 3},
            "RC8_OPTION": {"value": 0},
            "RC3_TRIM": {"value": 1500},
            "RC3_DZ": {"value": 30},
            "RC_OPTIONS": {"value": 2},
            "MODE_CH": {"value": 0},
        }
        self.reader = SimpleNamespace(
            lock=RLock(), clock=lambda: self.now, heartbeat_safety_serial=1
        )
        self.disarm = Mock()
        self.disarm._heartbeat.side_effect = lambda now: (
            now,
            SimpleNamespace(base_mode=0, custom_mode=4),
            (1, 1),
            1,
            0,
        )
        self.stop = Mock(storage_fault=False, committed_latch=True)
        self.stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
        self.stop.bench.disarm_pending.return_value = False
        self.packets = []
        self.link = BenchBrakeLink(
            self.reader,
            self.disarm,
            self.stop,
            mav.MAVLink(None, 255, 190),
            lambda: {"at": self.now, "channels": {"3": self.throttle, "8": self.pwm}},
            parameters=lambda: self.params,
            inhibited=lambda: self.inhibit,
            write=self.write,
            web_direct=True,
            rc_interval_blocker=lambda: "BRAKE_RC_INTERVAL_GET_SENT",
            rc_health=lambda: dict(at=self.now, present=0, enabled=0, health=0),
        )

    def write(self, fd, raw):
        packet, = mav.MAVLink(None).parse_buffer(raw)
        self.packets.append(packet.value)
        return len(raw)

    def tick(self, elapsed=0.11):
        self.now += elapsed
        self.link.observe_front("RELEASED", self.now)
        self.link.tick(None)

    def test_setup_deadline_starts_at_ready_not_boot(self):
        boot_deadline = self.link.setup_deadline
        self.assertAlmostEqual(boot_deadline, 100.0 + 30.0)
        self.tick()
        self.assertEqual(self.link.phase, "BENCH_READY")
        # Fresh operator window from READY time (now after tick ≈ 100.11).
        self.assertAlmostEqual(self.link.setup_deadline, self.now + 30.0, places=3)
        self.assertGreater(self.link.setup_deadline, boot_deadline)

    def test_no_auto_extend_after_expiry(self):
        self.tick()
        self.link.setup_deadline = self.now - 0.01
        self.tick()
        self.assertEqual(self.link.phase, "BENCH_FINISHED")
        self.assertEqual(self.link.fault_reason, "BENCH_WINDOW_EXPIRED")
        # Expiry is terminal — deadline must not be refreshed.
        self.assertLess(self.link.setup_deadline, self.now)

    def test_status_exposes_remaining_and_apply_independent(self):
        self.tick()
        owner = OwnerProductionStop.__new__(OwnerProductionStop)
        owner.brake = self.link
        status = OwnerProductionStop._web_brake_status(owner, self.now)
        self.assertEqual(status["mode"], "WEB")
        self.assertIsNone(status["release_blocker"])
        self.assertTrue(status["apply_available"])
        self.assertIsNone(status["apply_blocker"])
        self.assertGreaterEqual(status["setup_remaining_s"], 29.0)
        self.assertIsNone(status["release_remaining_s"])
        # RELEASE blocked must not clear APPLY availability.
        self.link.phase = "BENCH_WAIT_APPLY"
        self.link.wait_reason = "BRAKE_UGVB_SERVICE_UNREAD"
        status = OwnerProductionStop._web_brake_status(owner, self.now)
        self.assertEqual(status["release_blocker"], "BRAKE_HOLD_LEASE_UNAVAILABLE")
        self.assertTrue(status["apply_available"])

    def test_hmi_owner_lua_release_apply_chain(self):
        """Simulate authorized WEB RELEASE + KEEP + APPLY without physical motion."""
        self.tick()
        self.assertEqual(self.link.phase, "BENCH_READY")
        self.assertIsNone(self.link.web_release_blocker(self.now))
        # HMI release → Owner accept (server gate already checked).
        self.link.accept_web_release("req-1", actor_id=42)
        self.assertTrue(self.link.keep_web_release("req-1", 42, self.now + 0.05))
        self.now += 0.12
        self.link.observe_front("RELEASED", self.now)
        self.link.tick(None)
        self.assertEqual(self.link.phase, "BENCH_RELEASE")
        self.assertEqual(self.link.LEASE, 0.35)
        self.assertEqual(self.link.release_s, 15.0)
        # Lua contract: WEB direct must not require rc_valid for manual_release.
        lua = (PATCH / ".." / ".." / "web-release-fail-1805" / "payload" / "pixhawk" / "ugv_brake.lua")
        if not lua.is_file():
            lua = ROOT / "pixhawk" / "ugv_brake.lua"
        if not lua.is_file():
            lua = ROOT / "patches" / "web-release-fail-1805" / "payload" / "pixhawk" / "ugv_brake.lua"
        text = lua.read_text(encoding="utf-8")
        self.assertIn("local manual_release = direct or", text)
        self.assertIn("if service and not direct then", text)
        # HMI APPLY cancels via stop path (Owner cancel_service BENCH_STOP is GPIO/APPLY latch).
        self.link.cancel_service("BENCH_STOP")
        self.assertEqual(self.link.phase, "BENCH_FINISHED")
        self.assertEqual(self.link.fault_reason, "BENCH_STOP")

    def test_hmi_js_shows_per_button_reasons_and_remaining(self):
        js = (PATCH / "frontend" / "brakes.js").read_text(encoding="utf-8")
        self.assertIn("function releaseDisabledReason", js)
        self.assertIn("function applyDisabledReason", js)
        self.assertIn("setup_remaining_s", js)
        self.assertIn("release_remaining_s", js)
        self.assertIn("APPLY/STOP доступні незалежно", js)
        self.assertIn("BRAKE_STATUS_UNAVAILABLE", js)
        # APPLY not gated on release_blocker.
        self.assertIn("appWhy != null", js)
        self.assertIn("relWhy != null", js)
        self.assertIn("current.service_mode !== 'WEB'", js)

    def test_recorder_defers_setup_until_near_go(self):
        src = (ROOT / "web_no_elrs_physical_cycle.py").read_text(encoding="utf-8")
        self.assertIn("PROFILE_LEAD_S = 16.0", src)
        self.assertIn("MIN_SETUP_REMAIN_S = 20.0", src)
        self.assertNotIn("start - 23 - time.time()", src)
        self.assertIn("setup_remaining", src)
        self.assertIn("RELEASE_WINDOW_S = 15.0", src)
        self.assertIn("Insufficient setup_remaining", src)

    def test_telemetry_bridge_forwards_remaining(self):
        tb = (PATCH / "frontend" / "telemetry_bridge.py").read_text(encoding="utf-8")
        self.assertIn("setup_remaining_s", tb)
        self.assertIn("release_remaining_s", tb)
        self.assertIn("apply_blocker", tb)
        # PWM gate retained (no bypass).
        self.assertIn("BRAKE_PWM_UNCONFIRMED", tb)


if __name__ == "__main__":
    unittest.main(verbosity=2)
