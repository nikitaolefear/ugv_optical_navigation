#!/usr/bin/env python3
"""Local Unix IPC checks for Gateway LIVE ingress. No Pi, no serial."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "payload"
VENDOR = ROOT / "test_vendor"
INSTALLER = ROOT / "ugv-beta1-gateway-live-installer.py"
BASELINE_GATEWAY = ROOT / "baseline" / "gateway.py"
BASELINE_IPC = ROOT / "baseline" / "ipc.py"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unix_supported() -> bool:
    return hasattr(__import__("socket"), "AF_UNIX") and os.name == "posix"


class DummyEngine:
    def request(self, actor_id, actor, request_id):
        return {
            "id": request_id,
            "actor_id": actor_id,
            "state": "QUEUED",
            "delivery_state": "QUEUED",
            "command_outcome": "UNKNOWN",
            "observation_state": "UNKNOWN",
            "observation_pending": True,
            "heartbeat_age_s": None,
            "heartbeat_rx_serial": None,
            "heartbeat_observed_at": None,
            "heartbeat_source": None,
            "heartbeat_freshness_s": 1.5,
        }

    def status(self, actor_id, request_id):
        return self.request(actor_id, "status", request_id)


class GatewayLive294Tests(unittest.TestCase):
    def test_payload_has_explicit_live_routes_and_no_universal_proxy(self):
        text = (PAYLOAD / "disarm_control" / "gateway.py").read_text(encoding="utf-8")
        self.assertIn("--live-socket", text)
        self.assertIn("'MISSION_PREVIEW': gateway.mission_preview", text)
        self.assertIn("MOTION_OPERATIONS", text)
        self.assertNotIn("forward_any", text)
        self.assertNotIn("proxy_all", text)
        legacy = text.split("live_server = None", 1)[0]
        self.assertIn("allowed_uid=args.frontend_uid", text)
        self.assertIn("MISSION_STATUS", legacy)

    def test_installer_apply_rollback_temp_package(self):
        verify = subprocess.run([sys.executable, str(INSTALLER), "verify"], capture_output=True, text=True)
        self.assertEqual(verify.returncode, 0, verify.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "package" / "disarm_control"
            package.mkdir(parents=True)
            shutil.copy2(BASELINE_GATEWAY, package / "gateway.py")
            shutil.copy2(BASELINE_IPC, package / "ipc.py")
            backup = Path(tmp) / "backup"
            apply = subprocess.run(
                [sys.executable, str(INSTALLER), "apply", "--package", str(Path(tmp) / "package"),
                 "--backup", str(backup)],
                capture_output=True, text=True,
            )
            self.assertEqual(apply.returncode, 0, apply.stderr + apply.stdout)
            self.assertIn("--live-socket", (package / "gateway.py").read_text(encoding="utf-8"))
            rollback = subprocess.run(
                [sys.executable, str(INSTALLER), "rollback", "--package", str(Path(tmp) / "package"),
                 "--backup", str(backup)],
                capture_output=True, text=True,
            )
            self.assertEqual(rollback.returncode, 0, rollback.stderr + rollback.stdout)
            self.assertEqual(sha256(package / "gateway.py"), sha256(BASELINE_GATEWAY))
            self.assertEqual(sha256(package / "ipc.py"), sha256(BASELINE_IPC))

    @unittest.skipUnless(unix_supported(), "Unix IPC requires Linux")
    def test_unix_ipc_live_and_legacy_with_test_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runtime = tmp / "runtime" / "disarm_control"
            runtime.mkdir(parents=True)
            (runtime / "__init__.py").write_text("", encoding="utf-8")
            for name in ("engine.py", "inhibit.py", "ledger_policy.py"):
                shutil.copy2(VENDOR / "disarm_control" / name, runtime / name)
            shutil.copy2(PAYLOAD / "disarm_control" / "gateway.py", runtime / "gateway.py")
            shutil.copy2(PAYLOAD / "disarm_control" / "ipc.py", runtime / "ipc.py")
            sys.path.insert(0, str(tmp / "runtime"))
            from disarm_control.gateway import CommandGateway
            from disarm_control.ipc import OwnerClient, OwnerServer, SocketPolicy
            os.chmod(tmp, 0o700)
            owner_sock = tmp / "owner.sock"
            legacy_sock = tmp / "legacy.sock"
            live_sock = tmp / "live.sock"
            uid = os.getuid()
            policy = SocketPolicy(uid)

            class TestOwner(DummyEngine):
                def arm(self, actor_id, actor, request_id):
                    return {"id": request_id, "actor_id": actor_id, "state": "QUEUED", "op": "ARM"}

                def mission(self, actor_id, actor, request_id, payload):
                    return {"id": request_id, "actor_id": actor_id, "runtime": "owner",
                            "state": "DRAFT", "payload": payload}

                def motion(self, actor_id, actor, request_id, payload):
                    return {"id": request_id, "actor_id": actor_id, "state": "REQUESTED",
                            "payload": payload}

            owner_impl = TestOwner()
            owner = OwnerServer(
                owner_impl, owner_sock, allowed_uid=uid, policy=policy,
                arm_operations={"ARM": owner_impl.arm},
                mission_operations={
                    "MISSION_PREVIEW": owner_impl.mission,
                    "MISSION_REQUEST": owner_impl.mission,
                    "MISSION_STATUS": owner_impl.mission,
                },
                motion_operations={
                    "MOTION_START": owner_impl.motion,
                    "MOTION_PAUSE": owner_impl.motion,
                    "MOTION_RESUME": owner_impl.motion,
                    "MOTION_STOP": owner_impl.motion,
                    "MOTION_STATUS": owner_impl.motion,
                },
            )
            backend = OwnerClient(owner_sock, policy=policy, timeout=1.0)
            gateway = CommandGateway(backend, enabled=True, live_enabled=True)
            legacy = OwnerServer(
                gateway, legacy_sock, allowed_uid=uid, policy=policy,
                mission_operations={"MISSION_STATUS": gateway.mission_status},
            )
            live = OwnerServer(
                gateway, live_sock, allowed_uid=uid, policy=policy,
                arm_operations={"ARM": gateway.arm_request},
                mission_operations={
                    "MISSION_PREVIEW": gateway.mission_preview,
                    "MISSION_REQUEST": gateway.mission_request,
                },
                motion_operations={
                    op: (lambda operation: lambda actor_id, actor, request_id, payload:
                         gateway.motion_request(operation, actor_id, actor, request_id, payload))(op)
                    for op in ("MOTION_START", "MOTION_PAUSE", "MOTION_RESUME", "MOTION_STOP", "MOTION_STATUS")
                },
            )
            owner.start()
            legacy.start()
            live.start()
            try:
                time.sleep(0.05)
                actor = {"id": 1, "username": "operator"}
                live_client = OwnerClient(live_sock, policy=policy, timeout=1.0)
                legacy_client = OwnerClient(legacy_sock, policy=policy, timeout=1.0)
                status = live_client.call("STATUS", actor, str(uuid.uuid4()))
                self.assertTrue(status["ok"])
                arm = live_client.call("ARM", actor, str(uuid.uuid4()))
                self.assertTrue(arm["ok"])
                self.assertEqual(arm["command"]["op"], "ARM")
                preview = live_client.call("MISSION_PREVIEW", actor, str(uuid.uuid4()),
                                           payload={"start": "home"})
                self.assertTrue(preview["ok"])
                request = live_client.call("MISSION_REQUEST", actor, str(uuid.uuid4()),
                                           payload={"start": "home"})
                self.assertTrue(request["ok"])
                for op in ("MOTION_START", "MOTION_PAUSE", "MOTION_RESUME", "MOTION_STOP", "MOTION_STATUS"):
                    reply = live_client.call(op, actor, str(uuid.uuid4()), payload={})
                    self.assertTrue(reply["ok"], op)
                unknown = live_client.call("BRAKE_APPLY", actor, str(uuid.uuid4()))
                self.assertFalse(unknown["ok"])
                self.assertEqual(unknown["error"], "UNKNOWN_OPERATION")
                legacy_preview = legacy_client.call("MISSION_PREVIEW", actor, str(uuid.uuid4()),
                                                    payload={"start": "home"})
                self.assertFalse(legacy_preview["ok"])
                self.assertIn(legacy_preview["error"], ("UNKNOWN_OPERATION", "INVALID_REQUEST"))
                disarm = legacy_client.call("DISARM", actor, str(uuid.uuid4()))
                self.assertTrue(disarm["ok"])
                gateway.set_live_enabled(False)
                blocked = live_client.call("MOTION_START", actor, str(uuid.uuid4()), payload={})
                self.assertFalse(blocked["ok"])
                self.assertEqual(blocked["error"], "LIVE_DISABLED")
                stop = live_client.call("MOTION_STOP", actor, str(uuid.uuid4()), payload={})
                self.assertTrue(stop["ok"])
            finally:
                live.close()
                legacy.close()
                owner.close()


if __name__ == "__main__":
    unittest.main()
