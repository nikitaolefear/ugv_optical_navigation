#!/usr/bin/env python3
"""Targeted 29.6 checks. No Pi, no serial, no ARM on a physical Owner."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "BETA1-LIVE-CONTROL"))
sys.path.insert(0, str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi"))

from live_admission import admission_from_env, motion_ready, permissions  # noqa: E402

INSTALLER = PKG / "ugv-beta1-live-control-installer.py"


class Admission(unittest.TestCase):
    def test_default_fail_closed(self):
        admission = admission_from_env({})
        self.assertEqual(admission, {"commands": False, "protective": False, "gateway": False})
        self.assertFalse(motion_ready(admission, {"ok": True}, {"ok": True}))
        perms = permissions(admission, role="operator", status={"ok": True}, motion={"ok": True})
        self.assertFalse(perms["START"]["allowed"])
        self.assertFalse(perms["STOP"]["allowed"])

    def test_observer_never_gets_commands(self):
        admission = {"commands": True, "protective": True, "gateway": True}
        perms = permissions(admission, role="observer", status={"ok": True, "ipc": "confirmed"},
                            motion={"ok": True, "ipc": "confirmed"},
                            nav={"owner_ready": True, "stage": "READY"})
        self.assertTrue(all(item["allowed"] is False for item in perms.values()))


class Catalog(unittest.TestCase):
    def test_standard_backend_not_isolated_harness(self):
        start = (ROOT / "BETA1-LIVE-CONTROL/start_backend.py").read_text(encoding="utf-8")
        mission = (ROOT / "BETA1-LIVE-CONTROL/mission_api.py").read_text(encoding="utf-8")
        self.assertIn("install_mission_api", start)
        self.assertIn("gateway_live_from_env", start)
        self.assertNotIn("test-mission", mission)
        self.assertIn("MISSION_PREVIEW", mission)


class Installer(unittest.TestCase):
    def test_local_apply_preserves_autostart_and_rollbacks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "opt"
            units = Path(tmp) / "units"
            wants = units / "multi-user.target.wants"
            backup = Path(tmp) / "backup"
            root.mkdir()
            wants.mkdir(parents=True)
            (root / "BETA1-LIVE-CONTROL").mkdir()
            (root / "hmi/beta1-frontend/static").mkdir(parents=True)
            (root / "deploy_snapshot_20261116/hmi/web_hmi/beta1").mkdir(parents=True)
            (root / "BETA1-LIVE-CONTROL/start_backend.py").write_text("OLD_BACKEND\n", encoding="utf-8")
            (root / "hmi/beta1-frontend/serve.py").write_text("OLD_SERVE\n", encoding="utf-8")
            (root / "hmi/beta1-frontend/index.html").write_text("OLD_HTML\n", encoding="utf-8")
            (root / "deploy_snapshot_20261116/hmi/web_hmi/beta1/__init__.py").write_text("OLD_INIT\n", encoding="utf-8")
            for name in ("ugv-beta1-control-backend.service", "ugv-beta1-control-frontend.service"):
                (units / name).write_text("[Unit]\n", encoding="utf-8")
                try:
                    (wants / name).symlink_to("../" + name)
                except OSError:
                    (wants / name).write_text("link-unavailable\n", encoding="utf-8")
            env = os.environ.copy()
            env["UGV_LIVE_CONTROL_ROOT"] = str(root)
            env["UGV_LIVE_CONTROL_UNITS"] = str(units)
            env["UGV_LIVE_CONTROL_BACKUP"] = str(backup)
            verify = subprocess.check_output([sys.executable, str(INSTALLER), "verify"], text=True)
            self.assertIn("PAYLOAD_OK", verify)
            subprocess.check_call([sys.executable, str(INSTALLER), "preflight", "--local"], env=env)
            subprocess.check_call([sys.executable, str(INSTALLER), "apply", "--local"], env=env)
            installed = (root / "BETA1-LIVE-CONTROL/start_backend.py").read_text(encoding="utf-8")
            self.assertIn("LiveBridge", installed)
            subprocess.check_call([sys.executable, str(INSTALLER), "rollback", "--local"], env=env)
            self.assertEqual((root / "BETA1-LIVE-CONTROL/start_backend.py").read_text(encoding="utf-8"),
                             "OLD_BACKEND\n")

    def test_payload_hashes_match_sources(self):
        manifest = json.loads((PKG / "payload/MANIFEST.json").read_text(encoding="utf-8"))
        for name, digest in manifest["files"].items():
            path = PKG / "payload" / name
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
