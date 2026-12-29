"""Local installer verify/apply/rollback against a temporary payload. No Pi, no camera."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "ugv-beta1-id24-detect-fix-installer.py"
BASELINE_WORKER = ROOT / "baseline" / "owner_optical_worker.py"
BASELINE_NAV = ROOT / "baseline" / "externalnav.py"
NEW_WORKER = ROOT / "payload" / "optical" / "owner_optical_worker.py"
NEW_NAV = ROOT / "payload" / "owner" / "stop_latch_test" / "externalnav.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_installer(command, payload, backup):
    return subprocess.run(
        [sys.executable, str(INSTALLER), command, "--payload", str(payload), "--backup", str(backup)],
        capture_output=True, text=True)


class InstallerLocalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not INSTALLER.is_file():
            raise unittest.SkipTest("installer has not been built")

    def test_verify_only(self):
        proc = subprocess.run([sys.executable, str(INSTALLER), "verify"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("VERIFY_OK", proc.stdout)
        self.assertIn("NO_INSTALL", proc.stdout)
        self.assertIn("DETECTOR_ADAPTIVE_THRESH_CONSTANT_4", proc.stdout)

    def test_apply_status_rollback_temp_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp) / "payload"
            backup = Path(tmp) / "backup"
            (payload / "optical").mkdir(parents=True)
            (payload / "owner" / "stop_latch_test").mkdir(parents=True)
            shutil.copy2(BASELINE_WORKER, payload / "optical" / "owner_optical_worker.py")
            shutil.copy2(BASELINE_NAV, payload / "owner" / "stop_latch_test" / "externalnav.py")
            for name in ("marker_map.json", "camera_calibration_fisheye.npz",
                         "rover_config.json", "pose_transform_2d.py"):
                (payload / "optical" / name).write_bytes(b"local-pin-placeholder-" + name.encode())
            before_assets = {name: sha256(payload / "optical" / name) for name in
                             ("marker_map.json", "camera_calibration_fisheye.npz",
                              "rover_config.json", "pose_transform_2d.py")}
            pre = run_installer("preflight", payload, backup)
            self.assertEqual(pre.returncode, 0, pre.stderr + pre.stdout)
            apply = run_installer("apply", payload, backup)
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            self.assertEqual(sha256(payload / "optical" / "owner_optical_worker.py"), sha256(NEW_WORKER))
            self.assertEqual(sha256(payload / "owner" / "stop_latch_test" / "externalnav.py"), sha256(NEW_NAV))
            after_assets = {name: sha256(payload / "optical" / name) for name in before_assets}
            self.assertEqual(before_assets, after_assets)
            status = run_installer("status", payload, backup)
            self.assertEqual(status.returncode, 0, status.stderr + status.stdout)
            self.assertIn("INSTALLED", status.stdout)
            rollback = run_installer("rollback", payload, backup)
            self.assertEqual(rollback.returncode, 0, rollback.stderr + rollback.stdout)
            self.assertEqual(sha256(payload / "optical" / "owner_optical_worker.py"), sha256(BASELINE_WORKER))
            self.assertEqual(sha256(payload / "owner" / "stop_latch_test" / "externalnav.py"), sha256(BASELINE_NAV))


if __name__ == "__main__":
    unittest.main()
