"""Minimal local tests for ExternalNav optical diagnostics.

No camera is opened. Accept/reject thresholds stay at 0.2 s.
"""
from __future__ import annotations

import importlib.util
import sys
import threading
import time
import types
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKER_PATH = ROOT / "payload" / "optical" / "owner_optical_worker.py"
NAV_PATH = ROOT / "payload" / "owner" / "stop_latch_test" / "externalnav.py"
BASELINE_NAV = ROOT / "baseline" / "externalnav.py"


def _install_worker_stubs():
    if "cv2" not in sys.modules:
        cv2 = types.ModuleType("cv2")
        cv2.error = type("error", (Exception,), {})
        aruco = types.ModuleType("cv2.aruco")
        aruco.DICT_5X5_50 = 0
        aruco.getPredefinedDictionary = lambda *_: None
        aruco.DetectorParameters = lambda: None
        aruco.ArucoDetector = lambda *_: None
        cv2.aruco = aruco
        cv2.fisheye = types.SimpleNamespace()
        sys.modules["cv2"] = cv2
        sys.modules["cv2.aruco"] = aruco
    if "numpy" not in sys.modules:
        sys.modules["numpy"] = types.ModuleType("numpy")
    if "aruco_active_marker_selector_v8" not in sys.modules:
        v8 = types.ModuleType("aruco_active_marker_selector_v8")
        v8.MARKER_IDS = (23, 24, 25)
        v8.DIM = (1280, 720)
        v8.MARKER_SIZE = 0.283
        v8.rover_config = {"fisheye_balance": 0.9}
        v8.POSE_KEYS = ("front_distance", "rover_lateral", "rover_yaw")
        sys.modules["aruco_active_marker_selector_v8"] = v8
    if "pose_transform_2d" not in sys.modules:
        pt = types.ModuleType("pose_transform_2d")
        pt.camera_to_rover_pose = lambda x, y, yaw: (x, y, yaw)
        sys.modules["pose_transform_2d"] = pt


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class FakeClock:
    def __init__(self, start=100.0):
        self.now = start

    def __call__(self):
        return self.now


class FakeReader:
    def __init__(self, clock):
        self.clock = clock
        self.lock = threading.Lock()
        self.messages = {}
        self.state = "READING"
        self.source = (1, 1)


class DiagnosticCounterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _install_worker_stubs()
        cls.worker = load_module("owner_optical_worker_diag", WORKER_PATH)

    def test_synthetic_frames_increment_split_reject_counters(self):
        clock = FakeClock()
        diag = self.worker.OpticalDiagnostics(clock=clock)
        cases = [
            dict(chain_marker_detected=False, any_legacy_pose=False, any_shadow_pose=False,
                 camera_current_present=False, rover_flu_finite=False, acquired_at_present=True,
                 pnp_failed=False, geometry_failed=False, id24=False,
                 expect=self.worker.REJECT_MARKER_ABSENT),
            dict(chain_marker_detected=True, any_legacy_pose=False, any_shadow_pose=False,
                 camera_current_present=False, rover_flu_finite=False, acquired_at_present=True,
                 pnp_failed=True, geometry_failed=False, id24=True,
                 expect=self.worker.REJECT_PNP_FAILED),
            dict(chain_marker_detected=True, any_legacy_pose=True, any_shadow_pose=False,
                 camera_current_present=False, rover_flu_finite=False, acquired_at_present=True,
                 pnp_failed=False, geometry_failed=True, id24=True,
                 expect=self.worker.REJECT_GEOMETRY),
            dict(chain_marker_detected=True, any_legacy_pose=True, any_shadow_pose=True,
                 camera_current_present=True, rover_flu_finite=True, acquired_at_present=False,
                 pnp_failed=False, geometry_failed=False, id24=True,
                 expect=self.worker.REJECT_TIMESTAMP),
            dict(chain_marker_detected=True, any_legacy_pose=True, any_shadow_pose=True,
                 camera_current_present=False, rover_flu_finite=False, acquired_at_present=True,
                 pnp_failed=False, geometry_failed=False, id24=False,
                 expect=self.worker.REJECT_OTHER),
        ]
        for case in cases:
            reason = self.worker.classify_unpublished_frame(
                chain_marker_detected=case["chain_marker_detected"],
                any_legacy_pose=case["any_legacy_pose"],
                any_shadow_pose=case["any_shadow_pose"],
                camera_current_present=case["camera_current_present"],
                rover_flu_finite=case["rover_flu_finite"],
                acquired_at_present=case["acquired_at_present"],
                pnp_failed=case["pnp_failed"],
                geometry_failed=case["geometry_failed"],
            )
            self.assertEqual(reason, case["expect"])
            diag.record_frame(id24_detected=case["id24"], published=False, reject_reason=reason,
                              now=clock.now)
            clock.now += 0.05
        clock.now += 0.10
        diag.record_frame(id24_detected=True, published=True, now=clock.now)
        clock.now += 0.20
        diag.record_frame(id24_detected=True, published=True, now=clock.now)
        snap = diag.snapshot(now=clock.now)
        self.assertEqual(snap["frames_processed"], 7)
        self.assertEqual(snap["id24_detected"], 5)
        self.assertEqual(snap["marker_absent"], 1)
        self.assertEqual(snap["pnp_failed"], 1)
        self.assertEqual(snap["geometry_rejected"], 1)
        self.assertEqual(snap["timestamp_invalid"], 1)
        self.assertEqual(snap["other_rejected"], 1)
        self.assertEqual(snap["poses_accepted"], 2)
        self.assertAlmostEqual(snap["valid_pose_interval_s_last"], 0.20)
        self.assertGreater(snap["processing_fps"], 0)
        self.assertGreater(snap["valid_pose_hz"], 0)


class ExternalNavApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _install_worker_stubs()
        cls.worker = load_module("owner_optical_worker_diag_api", WORKER_PATH)
        cls.nav_mod = load_module("externalnav_diag", NAV_PATH)

    def _nav(self, clock):
        return self.nav_mod.ExternalNav(FakeReader(clock), tx=False, alignment_check=lambda: False)

    def _pose(self, stamp):
        return dict(acquired_at=stamp, source_marker=24, x=1.0, y=0.0, z=0.0,
                    q=[1.0, 0.0, 0.0, 0.0])

    def test_submit_none_keeps_reason_and_stores_reject_cause(self):
        clock = FakeClock()
        nav = self._nav(clock)
        nav.submit(self._pose(clock.now))
        self.assertIsNotNone(nav.pending)
        nav.submit(None, "PNP_FAILED")
        self.assertIsNone(nav.pending)
        self.assertEqual(nav.last_reason, "NO_CURRENT_VALID_POSE")
        self.assertEqual(nav.last_reject_reason, "PNP_FAILED")

    def test_pose_fresh_still_requires_pending_and_age_upto_0_2s(self):
        clock = FakeClock()
        nav = self._nav(clock)
        nav.submit(self._pose(clock.now))
        snap = nav.snapshot()
        self.assertTrue(snap["pose_fresh"])
        self.assertEqual(snap["reason"], "VALID_POSE")
        clock.now += 0.19
        snap = nav.snapshot()
        self.assertTrue(snap["pose_fresh"])
        clock.now += 0.02
        snap = nav.snapshot()
        self.assertFalse(snap["pose_fresh"])
        nav.submit(None, "MARKER_ABSENT")
        snap = nav.snapshot()
        self.assertFalse(snap["pose_fresh"])
        source = NAV_PATH.read_text(encoding="utf-8")
        baseline = BASELINE_NAV.read_text(encoding="utf-8")
        self.assertIn("0 <= age <= .2 and self.pending is not None", source)
        self.assertIn("0 <= age <= .2 and self.pending is not None", baseline)
        self.assertIn("not 0 <= now-stamp <= .2", source)
        self.assertIn("not 0 <= now-stamp <= .2", baseline)

    def test_snapshot_adds_diagnostic_fields_without_dropping_existing(self):
        clock = FakeClock()
        nav = self._nav(clock)
        nav.optical_diagnostics = self.worker.OpticalDiagnostics(clock=clock)
        nav.optical_diagnostics.record_frame(
            id24_detected=True, published=False, reject_reason="TIMESTAMP_INVALID", now=clock.now)
        nav.submit(None, "TIMESTAMP_INVALID")
        snap = nav.snapshot()
        for key in ("tx_enabled", "sent", "pose_fresh", "reason", "pose_age_s", "marker",
                    "camera_thread_alive", "finite_pose_count", "fault"):
            self.assertIn(key, snap)
        self.assertFalse(snap["tx_enabled"])
        self.assertEqual(snap["sent"], 0)
        self.assertEqual(snap["last_reject_reason"], "TIMESTAMP_INVALID")
        self.assertEqual(snap["diag_frames_processed"], 1)
        self.assertEqual(snap["diag_id24_detected"], 1)
        self.assertEqual(snap["diag_timestamp_invalid"], 1)
        self.assertIn("processing_fps", snap["optical_diagnostics"])
        self.assertIn("valid_pose_hz", snap["optical_diagnostics"])

    def test_valid_pose_accept_path_unchanged_for_fresh_id24(self):
        clock = FakeClock()
        nav = self._nav(clock)
        nav.submit(self._pose(clock.now))
        self.assertEqual(nav.sequence, 1)
        self.assertEqual(nav.last_reason, "VALID_POSE")
        nav.submit(self._pose(clock.now + 0.3))
        self.assertEqual(nav.last_reason, "INVALID_OR_STALE_POSE")
        self.assertIsNone(nav.pending)


if __name__ == "__main__":
    unittest.main()
