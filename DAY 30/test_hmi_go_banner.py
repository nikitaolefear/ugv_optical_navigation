"""Offline: GO phase file gates RELEASE only; APPLY untouched; countdowns server-side."""
from __future__ import annotations

import importlib.util
import json
import tempfile
import time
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
        self.path = Path(self.tmp.name) / "brake-test.json"
        self.addCleanup(self.tmp.cleanup)

    def test_no_file_no_go_gate(self):
        self.assertIsNone(phase.read_phase(self.path))
        self.assertIsNone(phase.go_release_blocker(None))
        status = {"release_blocker": None, "apply_available": True}
        phase.enrich_web_brake(status, None, 1000.0)
        self.assertIsNone(status["release_blocker"])
        self.assertIsNone(status["test_phase"])

    def test_wait_start_blocks_release_and_counts_down(self):
        phase.write_phase("WAIT_START", go_unix=1100, path=self.path, clock=lambda: 1000.0)
        data = phase.read_phase(self.path)
        self.assertEqual(data["phase"], "WAIT_START")
        self.assertEqual(phase.go_release_blocker(data), "BRAKE_TEST_GO_CLOSED")
        status = {"release_blocker": None, "apply_available": True}
        phase.enrich_web_brake(status, data, 1000.0)
        self.assertEqual(status["release_blocker"], "BRAKE_TEST_GO_CLOSED")
        self.assertEqual(status["go_remaining_s"], 100.0)
        self.assertTrue(status["apply_available"])

    def test_go_open_allows_release_gate(self):
        phase.write_phase("GO_OPEN", go_unix=1100, path=self.path, clock=lambda: 1100.0)
        data = phase.read_phase(self.path)
        self.assertIsNone(phase.go_release_blocker(data))
        status = {"release_blocker": None}
        phase.enrich_web_brake(status, data, 1100.0)
        self.assertIsNone(status["release_blocker"])
        self.assertEqual(status["test_phase"], "GO_OPEN")
        self.assertIsNone(status["go_remaining_s"])

    def test_release_active_skips_go_closed(self):
        phase.write_phase("RELEASE_ACTIVE", go_unix=1100, path=self.path)
        self.assertIsNone(phase.go_release_blocker(phase.read_phase(self.path)))

    def test_recording_countdown(self):
        phase.write_phase(
            "RECORDING", go_unix=1100, record_until_unix=2010.0, path=self.path, clock=lambda: 2000.0
        )
        status = {"release_blocker": None}
        phase.enrich_web_brake(status, phase.read_phase(self.path), 2000.0)
        self.assertEqual(status["record_remaining_s"], 10.0)
        self.assertEqual(status["release_blocker"], "BRAKE_TEST_GO_CLOSED")

    def test_clear_phase_removes_gate(self):
        phase.write_phase("WAIT_START", go_unix=1, path=self.path)
        phase.clear_phase(self.path)
        self.assertIsNone(phase.read_phase(self.path))

    def test_existing_blocker_not_overwritten(self):
        phase.write_phase("WAIT_START", go_unix=1100, path=self.path)
        status = {"release_blocker": "BRAKE_SERVICE_REQUIRED"}
        phase.enrich_web_brake(status, phase.read_phase(self.path), 1000.0)
        self.assertEqual(status["release_blocker"], "BRAKE_SERVICE_REQUIRED")


class OwnerGoGateTests(unittest.TestCase):
    """Lightweight stand-in: Owner RELEASE checks go_release_blocker before bench blocker."""

    def test_release_order_go_before_bench(self):
        # Documented contract used by owner_bridge.web_brake RELEASE branch.
        data = {"phase": "WAIT_START", "go_unix": 1}
        self.assertEqual(phase.go_release_blocker(data), "BRAKE_TEST_GO_CLOSED")
        data = {"phase": "GO_OPEN", "go_unix": 1}
        self.assertIsNone(phase.go_release_blocker(data))


class BrakesJsContractTests(unittest.TestCase):
    def test_banner_and_go_reason_present(self):
        js = (PATCH / "frontend" / "brakes.js").read_text(encoding="utf-8")
        self.assertTrue(js.lstrip().startswith("'use strict';"))
        self.assertIn("brake-test-banner", js)
        self.assertIn("BRAKE_TEST_GO_CLOSED", js)
        self.assertIn("ОЧІКУЙТЕ СТАРТУ", js)
        self.assertIn("СТАРТ", js)
        self.assertIn("RELEASE АКТИВНИЙ", js)
        self.assertIn("ТЕСТ ЗАВЕРШЕНО", js)
        self.assertIn("ТЕСТ ПЕРЕРВАНО", js)
        self.assertIn("не підтвердження фізики", js)
        self.assertIn("незалежно від GO", js)
        self.assertIn("day30-hmi-go-banner", js)

    def test_recorder_opens_go_before_announce(self):
        src = (PATCH / "web_no_elrs_physical_cycle.py").read_text(encoding="utf-8")
        self.assertIn("GO_OPEN", src)
        self.assertIn("WAIT_START", src)
        self.assertIn("clear_phase", src)
        # Must tolerate GO blocker when deciding СТАРТ.
        self.assertIn("GO_BLOCKER", src)
        idx_open = src.index("_set_phase('GO_OPEN'")
        idx_start = src.index("status_line(f'СТАРТ")
        self.assertLess(idx_open, idx_start)


class BrowserFixtureTests(unittest.TestCase):
    def test_fixture_lists_all_phases(self):
        fixture = ROOT / "patches" / "web-hmi-go-banner" / "browser-states.html"
        text = fixture.read_text(encoding="utf-8")
        for phase in ("WAIT_START", "GO_OPEN", "RELEASE_ACTIVE", "RECORDING", "DONE", "ABORTED"):
            self.assertIn(phase, text)


if __name__ == "__main__":
    unittest.main()
