import json
import tempfile
import unittest
from pathlib import Path

from . import create_app


class LiveReadonly(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8-sig"))
        self.tokens = {k: k * 4 for k in ("operator", "engineer", "simulator")}
        app = create_app(self.profile, self.tokens, tmp.name, "LIVE_READONLY")
        app.testing = True
        self.client = app.test_client()
        self.c, self.j, close = app.extensions["beta1"]
        self.addCleanup(close)
        self.t = 20000
        self.c.clock = lambda: self.t
        self.frame_body = dict(
            transport="LIVE_READONLY", armed=False, stopped=True, safe=False, localized=False,
            oriented=False, position_m=None, speed_mps=0, inhibit=True, watchdog_ok=True,
            estop=False, brake="APPLY", pwm_l_us=999, pwm_r_us=999, data={},
        )

    def call(self, url, body=None, status=200, role="operator", method=None):
        response = self.client.open(
            "/api/beta1/" + url,
            method=method or ("GET" if body is None else "POST"),
            headers={"Authorization": "Bearer " + self.tokens.get(role, "")},
            json=body,
        )
        self.assertEqual(response.status_code, status, response.data[:200])
        return response.json if response.is_json else response.data

    def publish(self, **changes):
        self.t += 50
        payload = dict(self.frame_body, **changes, ts_ms=self.t)
        self.call("owner/frame", payload, role="simulator")
        return payload

    def test_state_is_readonly_and_not_live_drive(self):
        self.publish()
        state = self.call("state")
        self.assertEqual(state["transport"], "LIVE_READONLY")
        self.assertTrue(state["fresh"])
        self.assertFalse(state["armed"])
        self.assertEqual(state["confirmed_brake"], "APPLY")
        self.assertEqual(state["pwm_us"], 999)
        self.assertFalse(state["traction_allowed"])
        self.assertTrue(state["deployment"]["readonly"])
        self.assertTrue(state["deployment"]["commands_blocked"])
        self.assertTrue(state["deployment"]["live_owner_connected"])
        self.assertFalse(state["deployment"]["live_confirmed"])
        self.assertFalse(state["deployment"]["live_drive_deployed"])

    def test_demo_frame_and_live_are_rejected(self):
        self.t += 50
        demo = dict(self.frame_body, transport="DEMO", ts_ms=self.t)
        self.call("owner/frame", demo, 409, "simulator")
        live = dict(self.frame_body, transport="LIVE", ts_ms=self.t + 50)
        self.call("owner/frame", live, 409, "simulator")

    def test_motion_commands_are_blocked(self):
        self.publish()
        for action in ("ARM", "DISARM", "START", "RELEASE", "SERVICE_ON", "APPLY"):
            self.call("commands", {"action": action}, 409)
        self.call("plan", dict(name="x", map_id=self.profile["map_id"], type="RETURN_HOME"), 409)

    def test_stop_remains_available_and_blocks_traction(self):
        self.publish()
        pending = self.call("commands", {"action": "STOP"}, 202)
        self.assertEqual(pending["action"], "STOP")
        self.publish(ack={"id": pending["id"], "ok": True})
        state = self.call("state")
        self.assertTrue(state["stop"])
        self.assertFalse(state["traction_allowed"])

    def test_engineering_is_unavailable(self):
        self.publish()
        self.call("engineering/brakes/state", status=503, role="engineer")
        self.call("engineering/brakes/commands", {"request_id": "x", "revision": 1,
                  "channel": "BOTH", "action": "APPLY"}, 503, "engineer")

    def test_live_transport_still_reserved(self):
        app = create_app(self.profile, self.tokens, tempfile.mkdtemp(), "LIVE")
        app.testing = True
        client = app.test_client()
        response = client.get("/api/beta1/state", headers={"Authorization": "Bearer " + self.tokens["operator"]})
        self.assertEqual(response.status_code, 503)
        app.extensions["beta1"][2]()


if __name__ == "__main__":
    unittest.main()
