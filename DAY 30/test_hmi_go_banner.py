"""Offline: GO phase armed+test_id+stale/corrupt gates; APPLY untouched; HMI reload safe."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PATCH = ROOT / "patches" / "web-hmi-go-banner" / "payload"
PHASE_MOD = PATCH / "production_stop" / "brake_test_phase.py"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


phase = load("brake_test_phase", PHASE_MOD)


class BrakeTestPhaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.phase_path = Path(self.tmp.name) / "brake-test.json"
        self.armed_path = Path(self.tmp.name) / "brake-test.armed"
        self.addCleanup(self.tmp.cleanup)
        self.kw = dict(phase_path=self.phase_path, armed_path=self.armed_path)

    def test_no_armed_no_go_gate(self):
        self.assertIsNone(phase.go_release_blocker(1000.0, **self.kw))
        status = {"release_blocker": None, "apply_available": True}
        phase.enrich_web_brake(status, now=1000.0, **self.kw)
        self.assertIsNone(status["release_blocker"])
        self.assertIsNone(status["test_phase"])

    def test_wait_start_blocks_release_and_counts_down(self):
        tid = phase.arm_test(1100, test_id="test-wait-1", clock=lambda: 1000.0, **self.kw)
        self.assertEqual(tid, "test-wait-1")
        self.assertEqual(phase.go_release_blocker(1000.0, **self.kw), "BRAKE_TEST_GO_CLOSED")
        status = {"release_blocker": None, "apply_available": True}
        phase.enrich_web_brake(status, now=1000.0, **self.kw)
        self.assertEqual(status["release_blocker"], "BRAKE_TEST_GO_CLOSED")
        self.assertEqual(status["go_remaining_s"], 100.0)
        self.assertEqual(status["test_id"], "test-wait-1")
        self.assertTrue(status["apply_available"])

    def test_go_open_allows_release_gate(self):
        phase.arm_test(1100, test_id="test-go-1", clock=lambda: 1099.0, **self.kw)
        phase.write_phase("GO_OPEN", go_unix=1100, test_id="test-go-1",
                          path=self.phase_path, clock=lambda: 1100.0)
        self.assertIsNone(phase.go_release_blocker(1100.0, **self.kw))
        status = {"release_blocker": None}
        phase.enrich_web_brake(status, now=1100.0, **self.kw)
        self.assertIsNone(status["release_blocker"])
        self.assertEqual(status["test_phase"], "GO_OPEN")

    def test_release_active_skips_go_closed(self):
        phase.arm_test(1100, test_id="test-rel-1", clock=lambda: 1100.0, **self.kw)
        phase.write_phase("RELEASE_ACTIVE", go_unix=1100, test_id="test-rel-1",
                          path=self.phase_path, clock=lambda: 1100.5)
        self.assertIsNone(phase.go_release_blocker(1100.5, **self.kw))

    def test_recording_countdown_blocks_new_release(self):
        phase.arm_test(1100, test_id="test-rec-1", clock=lambda: 2000.0, **self.kw)
        phase.write_phase(
            "RECORDING", go_unix=1100, record_until_unix=2010.0, test_id="test-rec-1",
            path=self.phase_path, clock=lambda: 2000.0,
        )
        status = {"release_blocker": None}
        phase.enrich_web_brake(status, now=2000.0, **self.kw)
        self.assertEqual(status["record_remaining_s"], 10.0)
        self.assertEqual(status["release_blocker"], "BRAKE_TEST_GO_CLOSED")

    def test_clear_phase_removes_gate(self):
        phase.arm_test(1, test_id="test-clear", **self.kw)
        phase.clear_phase(**self.kw)
        self.assertIsNone(phase.read_phase(self.phase_path))
        self.assertIsNone(phase.read_armed(self.armed_path))
        self.assertIsNone(phase.go_release_blocker(1000.0, **self.kw))

    def test_existing_blocker_not_overwritten(self):
        phase.arm_test(1100, test_id="test-keep", clock=lambda: 1000.0, **self.kw)
        status = {"release_blocker": "BRAKE_SERVICE_REQUIRED"}
        phase.enrich_web_brake(status, now=1000.0, **self.kw)
        self.assertEqual(status["release_blocker"], "BRAKE_SERVICE_REQUIRED")


class ExtraSafetyRequirementTests(unittest.TestCase):
    """Operator pre-install gates: missing/corrupt/stale, test_id, crash, HMI reload."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.phase_path = Path(self.tmp.name) / "brake-test.json"
        self.armed_path = Path(self.tmp.name) / "brake-test.armed"
        self.addCleanup(self.tmp.cleanup)
        self.kw = dict(phase_path=self.phase_path, armed_path=self.armed_path)

    def test_missing_json_while_armed_blocks_release(self):
        phase.arm_test(1100, test_id="tid-missing", clock=lambda: 1100.0, **self.kw)
        self.phase_path.unlink()
        self.assertEqual(
            phase.go_release_blocker(1100.0, **self.kw), "BRAKE_TEST_PHASE_INVALID"
        )

    def test_corrupt_json_while_armed_blocks_release(self):
        phase.arm_test(1100, test_id="tid-corrupt", clock=lambda: 1100.0, **self.kw)
        self.phase_path.write_text("{not-json", encoding="utf-8")
        self.assertEqual(
            phase.go_release_blocker(1100.0, **self.kw), "BRAKE_TEST_PHASE_INVALID"
        )

    def test_stale_json_while_armed_blocks_release(self):
        """Recorder crash/hang: GO_OPEN without heartbeat must not keep RELEASE open."""
        phase.arm_test(1100, test_id="tid-stale", clock=lambda: 1100.0, **self.kw)
        phase.write_phase(
            "GO_OPEN", go_unix=1100, test_id="tid-stale",
            path=self.phase_path, clock=lambda: 1100.0,
        )
        # Fresh → open
        self.assertIsNone(phase.go_release_blocker(1100.5, **self.kw))
        # Stale (> STALE_S) → closed (simulates dead recorder)
        self.assertEqual(
            phase.go_release_blocker(1100.0 + phase.STALE_S + 0.1, **self.kw),
            "BRAKE_TEST_PHASE_INVALID",
        )

    def test_test_id_mismatch_blocks_release(self):
        phase.arm_test(1100, test_id="tid-AAAA", clock=lambda: 1100.0, **self.kw)
        phase.write_phase(
            "GO_OPEN", go_unix=1100, test_id="tid-BBBB",
            path=self.phase_path, clock=lambda: 1100.0,
        )
        self.assertEqual(
            phase.go_release_blocker(1100.0, **self.kw), "BRAKE_TEST_PHASE_INVALID"
        )

    def test_orphan_go_open_without_armed_blocks(self):
        phase.write_phase(
            "GO_OPEN", go_unix=1100, test_id="orphan-1",
            path=self.phase_path, clock=lambda: 1100.0,
        )
        self.assertEqual(
            phase.go_release_blocker(1100.0, **self.kw), "BRAKE_TEST_PHASE_INVALID"
        )

    def test_hmi_reload_does_not_write_permission(self):
        js = (PATCH / "frontend" / "brakes.js").read_text(encoding="utf-8")
        for needle in (
            "brake-test.json",
            "brake-test.armed",
            "write_phase",
            "arm_test",
            "method: 'PUT'",
            'method: "PUT"',
            "method: 'PATCH'",
        ):
            self.assertNotIn(needle, js)
        # Banner may display GO_OPEN from server status; JS must not invent permission.
        self.assertNotIn("test_phase = 'GO_OPEN'", js)
        self.assertNotIn('test_phase = "GO_OPEN"', js)
        # Reload only polls status; permission is server-side.
        self.assertIn("/api/pixhawk/brakes/status", js)
        self.assertIn("BRAKE_TEST_PHASE_INVALID", js)


class OwnerGoGateTests(unittest.TestCase):
    def test_owner_calls_go_blocker_with_clock(self):
        src = (PATCH / "production_stop" / "owner_bridge.py").read_text(encoding="utf-8")
        self.assertIn("go_release_blocker(self.reader.clock())", src)
        self.assertIn("enrich_web_brake(status, now=now)", src)
        # APPLY path must not call go_release_blocker before returning REQUESTED.
        apply_idx = src.index("if operation == 'BRAKE_APPLY':")
        release_idx = src.index("go_release_blocker(self.reader.clock())")
        self.assertLess(apply_idx, release_idx)


class BrakesJsContractTests(unittest.TestCase):
    def test_banner_and_go_reason_present(self):
        js = (PATCH / "frontend" / "brakes.js").read_text(encoding="utf-8")
        self.assertTrue(js.lstrip().startswith("'use strict';"))
        self.assertIn("brake-test-banner", js)
        self.assertIn("BRAKE_TEST_GO_CLOSED", js)
        self.assertIn("BRAKE_TEST_PHASE_INVALID", js)
        self.assertIn("ОЧІКУЙТЕ СТАРТУ", js)
        self.assertIn("day30-hmi-go-banner", js)
        self.assertIn("не підтвердження фізики", js)

    def test_recorder_arms_and_heartbeats(self):
        src = (PATCH / "web_no_elrs_physical_cycle.py").read_text(encoding="utf-8")
        self.assertIn("arm_test", src)
        self.assertIn("heartbeat()", src)
        self.assertIn("GO_OPEN", src)
        self.assertIn("clear_phase", src)
        idx_open = src.index("_set_phase('GO_OPEN'")
        idx_start = src.index("status_line(f'СТАРТ")
        self.assertLess(idx_open, idx_start)


class BrowserFixtureTests(unittest.TestCase):
    def test_fixture_lists_all_phases(self):
        fixture = ROOT / "patches" / "web-hmi-go-banner" / "browser-states.html"
        text = fixture.read_text(encoding="utf-8")
        for name in ("WAIT_START", "GO_OPEN", "RELEASE_ACTIVE", "RECORDING", "DONE", "ABORTED"):
            self.assertIn(name, text)


if __name__ == "__main__":
    unittest.main()
