import json
import tempfile
import unittest
from pathlib import Path

from . import create_app


class LiveControl(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        profile = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8-sig"))
        self.tokens = {role: role * 4 for role in ("operator", "engineer", "simulator")}
        app = create_app(profile, self.tokens, root.name, transport="LIVE_CONTROL")
        self.addCleanup(app.extensions["beta1"][2])
        self.client = app.test_client()

    def call(self, endpoint, body=None, role="operator"):
        headers = {"Authorization": f"Bearer {self.tokens[role]}"} if role else {}
        return self.client.open("/api/beta1/" + endpoint, method="GET" if body is None else "POST",
                                headers=headers, json=body)

    def test_refusal_exposes_independent_protective_channel_state(self):
        state = self.call("state").json
        self.assertEqual(state["transport"], "LIVE_CONTROL")
        self.assertFalse(state["motion_ready"])
        self.assertFalse(state["protective_command_available"])
        for action in state["command_permissions"]:
            response = self.call("commands", {"action": action})
            self.assertEqual(response.status_code, 503)
            self.assertIsNone(response.json["ack"])
            self.assertFalse(response.json["delivered"])
            protective = action in {"STOP", "DISARM"}
            self.assertEqual(response.json["independent_stop_required"], protective)
            self.assertEqual(response.json["error"]["code"],
                             "protective_channel_unavailable" if protective else "physical_admission_unavailable")
        self.assertIsNone(self.call("state").json["pending"])

    def test_no_simulator_or_untrusted_channel(self):
        self.assertEqual(self.call("state", role=None).status_code, 401)
        self.assertEqual(self.call("owner/request", role="simulator").status_code, 503)
        self.assertEqual(self.call("owner/frame", {"transport": "DEMO"}, "simulator").status_code, 503)
        self.assertEqual(self.call("plan", {}).status_code, 503)
        self.assertEqual(self.call("engineering/brakes/state", role="engineer").status_code, 503)
        profile = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8-sig"))
        saved = self.call("missions", {
            "name": "library-only", "map_id": profile["map_id"],
            "type": "GO_TO_DISTANCE", "m": 2.0,
        })
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json["name"], "library-only")
