import json
import os
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "BETA1-LIVE-CONTROL"))
sys.path.insert(0, str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi"))

from beta1 import create_app
from live_admission import admission_from_env
from mission_api import LiveBridge, install_mission_api

TOKEN = "operator-token-29-6"


class MissionApiTests(unittest.TestCase):
    def _app(self, *, gateway=None, admission=None, nav_reader=None):
        profile = json.loads(
            (ROOT / "BETA1-OWNER-READONLY/config/profile_physical_markers.json")
            .read_text(encoding="utf-8-sig")
        )
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        app = create_app(
            profile,
            {
                "operator": TOKEN,
                "engineer": secrets.token_hex(24),
                "simulator": secrets.token_hex(24),
            },
            data.name,
            transport="LIVE_CONTROL",
        )
        self.addCleanup(app.extensions["beta1"][2])
        if admission is None:
            admission = admission_from_env({})
        if gateway is None:
            gateway = Mock()
            gateway.snapshot.side_effect = lambda op: {
                "ok": True,
                "ipc": "confirmed",
                "command": {"state": "IDLE"},
            }
            gateway.call.return_value = {"ok": True}
        if nav_reader is None:
            nav_reader = lambda: None
        bridge = LiveBridge(gateway, admission, nav_reader=nav_reader)

        def authenticate(req):
            header = req.headers.get("Authorization", "")
            if header == f"Bearer {TOKEN}":
                return {"id": 1, "username": "operator", "role": "operator"}
            proof = req.headers.get("X-UGV-Observer-Proof", "")
            user = req.headers.get("X-UGV-Observer-User", "")
            if user and len(proof) == 64 and all(c in "0123456789abcdef" for c in proof):
                return {"id": 2, "username": user, "role": "observer"}
            return None

        install_mission_api(app, bridge=bridge, authenticate=authenticate)
        app.testing = True
        return app, gateway

    def test_state_fail_closed_without_admission(self):
        app, _ = self._app()
        client = app.test_client()
        response = client.get("/api/beta1/state", headers={"Authorization": "Bearer " + TOKEN})
        self.assertEqual(response.status_code, 200)
        body = response.json
        self.assertEqual(body["transport"], "LIVE_CONTROL")
        self.assertFalse(body["motion_ready"])
        self.assertIsNone(body["ack"])

    def test_observer_cannot_command(self):
        app, gateway = self._app()
        client = app.test_client()
        response = client.post(
            "/api/beta1/commands",
            headers={
                "X-UGV-Observer-Proof": "a" * 64,
                "X-UGV-Observer-User": "tablet-observer",
            },
            json={"action": "STOP"},
        )
        self.assertEqual(response.status_code, 403)
        gateway.call.assert_not_called()

    def test_motion_refused_until_admitted(self):
        app, gateway = self._app()
        client = app.test_client()
        response = client.post(
            "/api/beta1/commands",
            headers={"Authorization": "Bearer " + TOKEN},
            json={"action": "ARM"},
        )
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json["delivered"])
        self.assertIsNone(response.json["physical_execution"])
        gateway.call.assert_not_called()

    def test_motion_accepted_when_admitted(self):
        env = {
            "BETA1_LIVE_COMMANDS": "1",
            "BETA1_LIVE_PROTECTIVE": "1",
            "BETA1_LIVE_GATEWAY": "1",
        }
        gateway = Mock()
        gateway.snapshot.side_effect = lambda op: {"ok": True, "ipc": "confirmed", "command": {"state": "IDLE"}}
        gateway.call.return_value = {"ok": True, "ipc": "queued"}
        admission = admission_from_env(env)
        nav = lambda: {"owner_ready": True, "stage": "READY"}
        app, gateway = self._app(gateway=gateway, admission=admission, nav_reader=nav)
        client = app.test_client()
        response = client.post(
            "/api/beta1/commands",
            headers={"Authorization": "Bearer " + TOKEN},
            json={"action": "ARM"},
        )
        self.assertEqual(response.status_code, 202)
        self.assertTrue(response.json["delivered"])
        self.assertIsNone(response.json["ack"])
        self.assertIsNone(response.json["physical_execution"])
        gateway.call.assert_called()

    def test_plan_allowed_without_motion_ready(self):
        app, gateway = self._app()
        client = app.test_client()
        mission = {"name": "HOME", "profile": "linear_home_2m_home"}
        response = client.post(
            "/api/beta1/plan",
            headers={"Authorization": "Bearer " + TOKEN},
            json=mission,
        )
        self.assertIn(response.status_code, (200, 202))
        self.assertIsNone(response.json.get("physical_execution"))

    def test_lost_reply_is_not_retried(self):
        env = {
            "BETA1_LIVE_COMMANDS": "1",
            "BETA1_LIVE_PROTECTIVE": "1",
            "BETA1_LIVE_GATEWAY": "1",
        }
        gateway = Mock()
        gateway.snapshot.side_effect = lambda op: {"ok": True, "ipc": "confirmed", "command": {"state": "IDLE"}}
        gateway.call.side_effect = TimeoutError("lost")
        nav = lambda: {"owner_ready": True, "stage": "READY"}
        app, gateway = self._app(
            gateway=gateway, admission=admission_from_env(env), nav_reader=nav,
        )
        client = app.test_client()
        response = client.post(
            "/api/beta1/commands",
            headers={"Authorization": "Bearer " + TOKEN},
            json={"action": "START"},
        )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json["error"]["code"], "TRANSPORT_RESULT_UNKNOWN")
        self.assertEqual(gateway.call.call_count, 1)


if __name__ == "__main__":
    unittest.main()
