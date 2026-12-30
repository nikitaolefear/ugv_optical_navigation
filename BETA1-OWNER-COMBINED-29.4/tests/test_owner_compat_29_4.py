#!/usr/bin/env python3
"""Compatibility of Owner packages 29.2 and 29.3. No Pi writes."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG_29_2 = ROOT / "BETA1-OWNER-MISSION-IPC-29.2"
PKG_29_3 = ROOT / "BETA1-NAV-BOOT-29.3"
COMBINED = ROOT / "BETA1-OWNER-COMBINED-29.4" / "ugv-beta1-owner-combined-installer.py"
INSTALL_29_2 = PKG_29_2 / "ugv-beta1-owner-mission-ipc-installer.py"
INSTALL_29_3 = PKG_29_3 / "ugv-beta1-nav-boot-installer.py"
HOLD_HB = ROOT / "BETA1-EXTERNALNAV-EKF-26.1" / "payload" / "owner" / "stop_latch_test" / "hold_runner.py"
DIAG = PKG_29_3 / "baseline" / "diagnostics.py"
IPC = PKG_29_2 / "baseline" / "owner_ipc.py"
MISSION = PKG_29_2 / "baseline" / "mission_owner.py"
DYNAMIC = PKG_29_2 / "baseline" / "dynamic_mission.py"
HOLD_HB_SHA = "e64eda9c06baa2d4ad249bff2005e022711ba8444a81dd288f3c25f55f0e27ca"
DIAG_SHA = "adc044562fd4c7810cdbfe37171bcd82e8f08d4c336b4703ab50b901804c11db"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(installer, command, payload, backup, first_motion=None):
    cmd = [sys.executable, str(installer), command, "--payload", str(payload),
           "--backup", str(backup), "--local"]
    if first_motion is not None:
        cmd.extend(["--first-motion", str(first_motion)])
    return subprocess.run(cmd, capture_output=True, text=True)


def seed(tmp: Path):
    payload = tmp / "payload"
    (payload / "owner" / "stop_latch_test").mkdir(parents=True)
    (payload / "disarm_control").mkdir(parents=True)
    (payload / "navigation").mkdir(parents=True)
    shutil.copy2(HOLD_HB, payload / "owner" / "stop_latch_test" / "hold_runner.py")
    shutil.copy2(DIAG, payload / "owner" / "stop_latch_test" / "diagnostics.py")
    shutil.copy2(IPC, payload / "disarm_control" / "ipc.py")
    shutil.copy2(MISSION, payload / "navigation" / "mission_owner.py")
    shutil.copy2(DYNAMIC, payload / "navigation" / "dynamic_mission.py")
    first = tmp / "first-motion"
    first.mkdir()
    vendor = ROOT / "DAY 42" / "first-motion"
    for name in ("owner_loop.py", "owner_wiring.py", "linear_traction_mission.py",
                 "controlled_mission_state.py"):
        shutil.copy2(vendor / name, first / name)
    return payload, first


class OwnerCompat294Tests(unittest.TestCase):
    def test_apply_29_2_then_29_3_keeps_both_fixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            payload, first = seed(tmp)
            apply_29_2 = run(INSTALL_29_2, "apply", payload, tmp / "b29_2", first)
            self.assertEqual(apply_29_2.returncode, 0, apply_29_2.stderr + apply_29_2.stdout)
            apply_29_3 = run(INSTALL_29_3, "apply", payload, tmp / "b29_3")
            self.assertEqual(apply_29_3.returncode, 0, apply_29_3.stderr + apply_29_3.stdout)
            hold = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            diag = (payload / "owner" / "stop_latch_test" / "diagnostics.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", hold)
            self.assertIn("/api/nav-boot", hold)
            self.assertIn("0 <= now - hb[0] < 1.5", hold)
            self.assertIn("WAIT_SRC2_READBACK", diag)
            refused = run(INSTALL_29_2, "rollback", payload, tmp / "b29_2", first)
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("REFUSE_ROLLBACK_WOULD_DROP_NAV_BOOT", refused.stderr)
            hold_after = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("/api/nav-boot", hold_after)
            self.assertIn("MOTION_OPERATIONS", hold_after)

    def test_apply_29_3_then_29_2_keeps_both_fixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            payload, first = seed(tmp)
            apply_29_3 = run(INSTALL_29_3, "apply", payload, tmp / "b29_3")
            self.assertEqual(apply_29_3.returncode, 0, apply_29_3.stderr + apply_29_3.stdout)
            apply_29_2 = run(INSTALL_29_2, "apply", payload, tmp / "b29_2", first)
            self.assertEqual(apply_29_2.returncode, 0, apply_29_2.stderr + apply_29_2.stdout)
            hold = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", hold)
            self.assertIn("/api/nav-boot", hold)
            refused = run(INSTALL_29_3, "rollback", payload, tmp / "b29_3")
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("REFUSE_ROLLBACK_WOULD_DROP_MISSION_IPC", refused.stderr)
            hold_after = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", hold_after)
            self.assertIn("/api/nav-boot", hold_after)

    def test_combined_apply_and_rollback(self):
        verify = subprocess.run([sys.executable, str(COMBINED), "verify"], capture_output=True, text=True)
        self.assertEqual(verify.returncode, 0, verify.stderr + verify.stdout)
        self.assertIn("ORDER_APPLY 29.2 then 29.3", verify.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            payload, first = seed(tmp)
            apply = subprocess.run(
                [sys.executable, str(COMBINED), "apply", "--payload", str(payload),
                 "--first-motion", str(first), "--backup", str(tmp / "combined"), "--local"],
                capture_output=True, text=True,
            )
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            hold = (payload / "owner" / "stop_latch_test" / "hold_runner.py").read_text(encoding="utf-8")
            self.assertIn("MOTION_OPERATIONS", hold)
            self.assertIn("/api/nav-boot", hold)
            rollback = subprocess.run(
                [sys.executable, str(COMBINED), "rollback", "--payload", str(payload),
                 "--first-motion", str(first), "--backup", str(tmp / "combined"), "--local"],
                capture_output=True, text=True,
            )
            self.assertEqual(rollback.returncode, 0, rollback.stderr + rollback.stdout)
            self.assertEqual(sha256(payload / "owner" / "stop_latch_test" / "hold_runner.py"), HOLD_HB_SHA)
            self.assertEqual(sha256(payload / "owner" / "stop_latch_test" / "diagnostics.py"), DIAG_SHA)


if __name__ == "__main__":
    unittest.main()
