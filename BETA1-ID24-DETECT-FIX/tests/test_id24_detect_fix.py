"""Local tests for the ID24 detector fix. No camera and no Pi."""
from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "payload" / "optical" / "owner_optical_worker.py"
NAV = ROOT / "payload" / "owner" / "stop_latch_test" / "externalnav.py"
BASELINE = ROOT / "baseline" / "owner_optical_worker.py"


class DetectFixTests(unittest.TestCase):
    def test_detector_constant_is_four_and_freshness_unchanged(self):
        source = WORKER.read_text(encoding="utf-8")
        baseline = BASELINE.read_text(encoding="utf-8")
        self.assertIn("detector_parameters.adaptiveThreshConstant = 4", source)
        self.assertNotIn("detector_parameters.adaptiveThreshConstant = 4", baseline)
        self.assertIn("0 <= age <= .2 and self.pending is not None", NAV.read_text(encoding="utf-8"))
        self.assertIn("MARKER_SIZE != 0.283" if "MARKER_SIZE" in source else "marker_size=0.283", source)
        self.assertIn("Requires 1280x720, marker_size=0.283 and balance=0.9", source)

    def test_hot_path_does_not_compute_laplacian_unless_dumping(self):
        source = WORKER.read_text(encoding="utf-8")
        run = source.split("def run(")[1]
        self.assertIn("if frame_dump.remaining <= 0:", run)
        self.assertIn("frame_dump.poll_idle()", run)
        dump_block = run.split("if frame_dump.remaining > 0:")[1].split("legacy = {}")[0]
        idle_block = run.split("corners, ids, rejected = detector.detectMarkers(gray)")[1].split(
            "if frame_dump.remaining > 0:")[0]
        self.assertIn("gray_image_stats(gray)", dump_block)
        self.assertNotIn("gray_image_stats(gray)", idle_block)
        self.assertNotIn("cv2.Laplacian", idle_block)


if __name__ == "__main__":
    unittest.main()
