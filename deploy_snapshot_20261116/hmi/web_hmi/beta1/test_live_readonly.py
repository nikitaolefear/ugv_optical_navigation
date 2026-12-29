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

    def test_unknown_speed_keeps_telemetry(self):
        self.publish(speed_mps=None, stopped=False,
                     data={"pixhawk": {"ts_ms": self.t, "heartbeat": True}})
        state = self.call("state")
        self.assertTrue(state["fresh"])
        self.assertIsNone(state["telemetry"]["speed_mps"])
        self.assertTrue(state["telemetry"]["data"]["pixhawk"]["heartbeat"])
        self.assertFalse(state["traction_allowed"])

    def test_power_frame_preserves_independent_esc_and_bms(self):
        channel = dict(id=2, voltage_v=68.12, temperature_c=10, current_a=1.5,
                       rpm=320, fresh=True, age_ms=80, source="ESC_TELEMETRY_1_TO_4")
        self.publish(data={"esc": {"ts_ms": self.t, "channels": [channel]},
                           "bms": {"ts_ms": self.t, "physical": True, "transport": "CAN",
                                   "voltage_v": 67.5, "current_a": 0}})
        state = self.call("state")
        data = state["telemetry"]["data"]
        self.assertEqual(data["esc"]["channels"], [channel])
        self.assertEqual(data["bms"]["status"], "FRESH")
        self.assertTrue(data["bms"]["physical"])
        self.assertEqual(data["bms"]["current_a"], 0)
        self.assertEqual(state["power"]["battery"]["status"], "UNKNOWN")
        self.t += 501
        self.assertIsNone(self.call("state")["telemetry"]["data"]["bms"]["voltage_v"])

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

    def test_operator_posts_including_stop_are_blocked(self):
        self.publish(data={"safety": {"ts_ms": self.t, "stop": True}})
        for action in ("STOP", "ARM", "DISARM", "START", "PAUSE", "RESUME", "CANCEL",
                       "RESET", "RELEASE", "APPLY", "SERVICE_ON", "SERVICE_OFF"):
            body = self.call("commands", {"action": action}, 409)
            self.assertEqual(body["error"]["code"], "readonly")
        self.call("defaults", {"forward_mps": 0.3}, 409, method="PUT")
        state = self.call("state")
        self.assertTrue(state["stop"])
        self.assertEqual(state["stop_source"], "physical_owner")
        self.assertFalse(state["traction_allowed"])

    def test_owner_frame_intake_stays_internal(self):
        self.publish(data={"safety": {"ts_ms": self.t, "stop": True}})
        frame = self.call("owner/request", role="simulator")
        self.assertIsNone(frame["pending"])
        self.call("owner/request", status=403, role="operator")

    def test_restart_and_nack_do_not_create_control_commands(self):
        self.c.halt("restart")
        for stop in (True, True, False):
            self.publish(speed_mps=None, stopped=False,
                         data={"safety": {"ts_ms": self.t, "stop": stop}},
                         ack={"id": "old-stop-id", "ok": False})
            state = self.call("state")
            self.assertIsNone(state["pending"])
            self.assertIsNone(state["ack"])
            self.assertIsNone(state["velocity_mps"])
            self.assertIs(state["stop"], stop)
            self.assertIs(state["stop_diagnostic"] is not None, stop)
        self.t += 501
        self.assertIsNone(self.call("state")["stop"])

    def test_engineering_is_unavailable(self):
        self.publish()
        self.call("engineering/brakes/state", status=503, role="engineer")
        self.call("engineering/brakes/commands", {"request_id": "x", "revision": 1,
                  "channel": "BOTH", "action": "APPLY"}, 503, "engineer")

    def test_unknown_stale_fault_and_no_demo_substitution(self):
        empty = self.call("state")
        self.assertEqual(empty["transport"], "LIVE_READONLY")
        self.assertFalse(empty["fresh"])
        self.assertIsNone(empty["stop"])
        self.assertEqual(empty["power"]["battery"]["status"], "UNKNOWN")
        self.assertIsNone(empty["power"]["battery"].get("voltage_v"))
        self.publish(data={
            "battery": {"ts_ms": self.t, "voltage_v": 63.25, "source": "owner"},
            "vesc_c": {"ts_ms": self.t, "voltage_v": 63.25, "rpm": 0, "duty": 0, "fault": 0},
            "vesc_d": {"ts_ms": self.t, "voltage_v": 63.5, "rpm": 0, "duty": 0, "fault": 0},
            "safety": {"ts_ms": self.t, "stop": True},
        })
        fresh = self.call("state")
        self.assertEqual(fresh["power"]["battery"]["voltage_v"], 63.25)
        self.assertNotEqual(fresh["power"]["battery"]["voltage_v"], 48.2)
        self.t += 600
        stale = self.call("state")
        self.assertFalse(stale["fresh"])
        self.assertEqual(stale["power"]["battery"]["status"], "STALE")
        self.assertIsNone(stale["stop"])
        self.publish(data={
            "battery": {"ts_ms": self.t, "voltage_v": 63.25, "fault": 1},
            "vesc_c": {"ts_ms": self.t, "voltage_v": 63.25, "rpm": 0, "duty": 0, "fault": 12},
            "vesc_d": {"ts_ms": self.t, "voltage_v": 63.5, "rpm": 0, "duty": 0, "fault": 0},
            "safety": {"ts_ms": self.t, "stop": True},
        })
        fault = self.call("state")
        self.assertEqual(fault["power"]["battery"]["status"], "FAULT")
        self.assertEqual(fault["power"]["vesc_c"]["status"], "FAULT")
        self.assertNotEqual(fault["power"]["vesc_c"].get("voltage_v"), None)

    def test_unauthenticated_state_is_rejected(self):
        response = self.client.get("/api/beta1/state")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json["error"]["code"], "unauthorized")

    def test_live_transport_still_reserved(self):
        app = create_app(self.profile, self.tokens, tempfile.mkdtemp(), "LIVE")
        app.testing = True
        client = app.test_client()
        response = client.get("/api/beta1/state", headers={"Authorization": "Bearer " + self.tokens["operator"]})
        self.assertEqual(response.status_code, 503)
        app.extensions["beta1"][2]()


if __name__ == "__main__":
    unittest.main()
