"""Local tests for ID24 image diagnostics. No camera, no Pi, detector unchanged."""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
WORKER_PATH = ROOT / "payload" / "optical" / "owner_optical_worker.py"
NAV_PATH = ROOT / "payload" / "owner" / "stop_latch_test" / "externalnav.py"
BASELINE_WORKER = ROOT / "baseline" / "owner_optical_worker.py"


def _install_stubs():
    if "cv2" not in sys.modules:
        cv2 = types.ModuleType("cv2")
        cv2.error = type("error", (Exception,), {})
        cv2.CV_64F = 6
        cv2.Laplacian = lambda array, _dtype: np.asarray(array, dtype=float)
        cv2.imwrite = lambda path, image: Path(path).write_bytes(b"PNG") or True
        cv2.createCLAHE = lambda **_kwargs: types.SimpleNamespace(apply=lambda image: image)
        aruco = types.ModuleType("cv2.aruco")
        aruco.DICT_5X5_50 = 0
        aruco.getPredefinedDictionary = lambda *_: object()
        aruco.DetectorParameters = lambda: types.SimpleNamespace(adaptiveThreshWinSizeMax=23)
        aruco.ArucoDetector = lambda *_: types.SimpleNamespace(
            detectMarkers=lambda _gray: (None, None, None))
        cv2.aruco = aruco
        cv2.fisheye = types.SimpleNamespace()
        sys.modules["cv2"] = cv2
        sys.modules["cv2.aruco"] = aruco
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


class Id24DiagnosticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _install_stubs()
        cls.worker = load_module("owner_optical_worker_id24", WORKER_PATH)
        cls.nav = load_module("externalnav_id24", NAV_PATH)

    def test_production_detector_parameters_remain_default(self):
        source = WORKER_PATH.read_text(encoding="utf-8")
        baseline = BASELINE_WORKER.read_text(encoding="utf-8")
        self.assertIn("cv2.aruco.DetectorParameters()", source)
        self.assertIn("cv2.aruco.DetectorParameters()", baseline)
        self.assertNotIn("adaptiveThreshWinSizeMax =", source.split("def run(")[1])
        self.assertIn("pose_fresh", NAV_PATH.read_text(encoding="utf-8"))
        self.assertIn("0 <= age <= .2 and self.pending is not None",
                      NAV_PATH.read_text(encoding="utf-8"))

    def test_marker_side_and_rejected_candidates_are_recorded(self):
        diag = self.worker.OpticalDiagnostics(clock=lambda: 10.0)
        sides = self.worker.marker_side_px(
            np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 46.0], [0.0, 46.0]]))
        self.assertAlmostEqual(sides["min_side_px"], 46.0)
        self.assertAlmostEqual(sides["max_side_px"], 100.0)
        diag.record_frame(
            id24_detected=False, published=False, reject_reason="MARKER_ABSENT", now=10.0,
            frame_diagnostics={"rejected_candidates": 3, "gray_mean": 80.0})
        snap = diag.snapshot(now=11.0)
        self.assertEqual(snap["rejected_candidates_last"], 3)
        self.assertEqual(snap["frames_with_rejected_candidates"], 1)
        self.assertEqual(snap["marker_absent"], 1)
        self.assertEqual(snap["id24_detected"], 0)

    def test_dump_uses_existing_frames_and_stops_at_bound(self):
        with tempfile.TemporaryDirectory() as tmp:
            request = Path(tmp) / "request"
            output = Path(tmp) / "frames"
            dump = self.worker.FrameDump(request, output, max_frames=2)
            gray = np.zeros((8, 8), dtype=np.uint8)
            dump.maybe_save(gray, {"id24_detected": False}, object())
            self.assertFalse(output.exists())
            request.write_text("8\n", encoding="utf-8")
            dump.maybe_save(gray, {"id24_detected": False}, object())
            dump.maybe_save(gray, {"id24_detected": True}, object())
            dump.maybe_save(gray, {"id24_detected": False}, object())
            self.assertEqual(dump.saved, 2)
            self.assertTrue((output / "DONE").is_file())
            summary = json.loads((output / "dump.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["saved"], 2)
            self.assertEqual(len(list(output.glob("frame_*.png"))), 2)

    def test_snapshot_keeps_tx_off_and_adds_frame_diagnostics(self):
        clock_now = {"t": 5.0}

        class Reader:
            def __init__(self):
                self.clock = lambda: clock_now["t"]
                self.lock = __import__("threading").Lock()
                self.messages = {}
                self.state = "READING"
                self.source = (1, 1)

        nav = self.nav.ExternalNav(Reader(), tx=False, alignment_check=lambda: False)
        nav.optical_diagnostics = self.worker.OpticalDiagnostics(clock=nav.reader.clock)
        nav.optical_diagnostics.record_frame(
            id24_detected=False, published=False, reject_reason="MARKER_ABSENT", now=5.0,
            frame_diagnostics={"rejected_candidates": 2, "ExposureTime": 8000})
        nav.submit(None, "MARKER_ABSENT")
        snap = nav.snapshot()
        self.assertFalse(snap["tx_enabled"])
        self.assertEqual(snap["sent"], 0)
        self.assertEqual(snap["diag_rejected_candidates_last"], 2)
        self.assertEqual(snap["diag_last_frame"]["ExposureTime"], 8000)
        self.assertFalse(snap["pose_fresh"])


if __name__ == "__main__":
    unittest.main()
