import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from start_backend import create_control_app


class ObservationOnly(unittest.TestCase):
    def test_reads_real_shape_without_importing_commands(self):
        source = {
            "transport": "LIVE_READONLY", "fresh": True, "stop": True, "armed": False,
            "deployment": {"readonly": True, "commands_blocked": True, "live_owner_connected": True},
            "telemetry": {"position_m": 1.25, "speed_mps": None},
            "ack": {"ok": True}, "pending": {"action": "START"}, "traction_allowed": True,
        }

        def response(request, **_):
            self.assertEqual(request.get_method(), "GET")
            url = request.full_url
            if url == "http://127.0.0.1:8084/api/nav-boot":
                return io.BytesIO(b"{}")
            self.assertEqual(url, "http://127.0.0.1:5052/api/beta1/state")
            return io.BytesIO(json.dumps(source).encode())

        with tempfile.TemporaryDirectory() as data, patch.dict(os.environ, {
            "BETA_OPERATOR": "operator-test-token", "BETA1_CONTROL_DATA": data,
        }), patch("urllib.request.OpenerDirector.open", side_effect=response):
            app = create_control_app()
            try:
                client = app.test_client()
                headers = {"Authorization": "Bearer operator-test-token"}
                state = client.get("/api/beta1/state", headers=headers).json
                self.assertEqual(state["telemetry"]["position_m"], 1.25)
                self.assertIsNone(state["ack"])
                self.assertIsNone(state["pending"])
                self.assertFalse(state["traction_allowed"])
                self.assertFalse(state["protective_command_available"])
                self.assertEqual(client.post("/api/beta1/commands", json={"action": "STOP"},
                                             headers=headers).status_code, 503)
                source["transport"] = "DEMO"
                state = client.get("/api/beta1/state", headers=headers).json
                self.assertFalse(state["fresh"])
                self.assertIsNone(state["telemetry"]["position_m"])
            finally:
                app.extensions["beta1"][2]()
