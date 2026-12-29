import json
import tempfile
import unittest
from pathlib import Path

from . import create_app
from .telemetry_status import bms_view


class BmsStatus(unittest.TestCase):
    def test_only_confirmed_fresh_physical_measurements(self):
        sample = dict(physical=True, transport="CAN", fresh=True, age_ms=200,
                      voltage_v=68.2, current_a=0, soc_pct=101)
        self.assertEqual(bms_view(None, True)["status"], "UNKNOWN")
        self.assertEqual(bms_view(dict(sample, physical=False), True)["status"], "UNKNOWN")
        self.assertEqual(bms_view(dict(sample, voltage_v=0, current_a=None), True)["status"], "UNKNOWN")
        self.assertEqual(bms_view(sample, True)["status"], "FRESH")
        self.assertEqual(bms_view(sample, True)["current_a"], 0)
        self.assertIsNone(bms_view(sample, True)["soc_pct"])
        stale = bms_view(dict(sample, age_ms=501), True)
        self.assertEqual(stale["status"], "STALE")
        self.assertIsNone(stale["voltage_v"])


class TelemetryStatus(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        profile = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8-sig"))
        self.tokens = {k: k * 4 for k in ("operator", "engineer", "simulator")}
        app = create_app(profile, self.tokens, tmp.name, "DEMO")
        app.testing = True
        self.client = app.test_client()
        self.c, self.j, close = app.extensions["beta1"]
        self.addCleanup(close)
        self.t = 10000
        self.c.clock = lambda: self.t
        self.base = dict(transport="DEMO", armed=False, stopped=True, safe=True, localized=True,
                         oriented=True, position_m=10, speed_mps=0, inhibit=False, watchdog_ok=True,
                         estop=False, brake="APPLY", data={})

    def call(self, url, body=None, role="operator"):
        response = self.client.open("/api/beta1/" + url, method="GET" if body is None else "POST",
                                    headers={"Authorization": "Bearer " + self.tokens[role]}, json=body)
        self.assertEqual(response.status_code, 200, response.data[:200])
        return response.json

    def frame(self, data):
        self.t += 50
        payload = dict(self.base, ts_ms=self.t, data=data)
        self.call("owner/frame", payload, role="simulator")
        return self.call("state")

    def test_missing_frame_is_unknown(self):
        state = self.call("state")
        self.assertEqual(state["power"]["battery"]["status"], "UNKNOWN")
        self.assertEqual(state["power"]["vesc_c"]["status"], "UNKNOWN")
        self.assertEqual(state["power"]["vesc_d"]["status"], "UNKNOWN")
        self.assertNotIn("battery", state["telemetry"]["data"])
        self.assertFalse(state["deployment"]["live_confirmed"])
        self.assertFalse(state["deployment"]["live_drive_deployed"])
        self.assertTrue(state["deployment"]["backend_code_present"])

    def test_vesc_does_not_fill_unknown_battery(self):
        state = self.frame({
            "vesc_c": {"ts_ms": self.t + 50, "voltage_v": 48.1, "rpm": 0, "duty": 0, "fault": 0},
            "vesc_d": {"ts_ms": self.t + 50, "voltage_v": 48.0, "rpm": 0, "duty": 0, "fault": 0},
        })
        self.assertNotIn("battery", state["telemetry"]["data"])
        self.assertEqual(state["power"]["battery"]["status"], "UNKNOWN")
        self.assertNotIn("voltage_v", state["power"]["battery"])
        self.assertNotEqual(state["power"]["battery"].get("voltage_v"), 48.1)
        self.assertEqual(state["telemetry"]["data"]["vesc_c"]["voltage_v"], 48.1)
        self.assertEqual(state["power"]["vesc_c"]["status"], "IDLE")
        self.assertEqual(state["telemetry"]["data"]["vesc_c"]["status"], "IDLE")

    def test_battery_and_vesc_follow_own_telemetry(self):
        ts = self.t + 50
        state = self.frame({
            "battery": {"ts_ms": ts, "voltage_v": 47.6, "current_a": 1.2, "soc_pct": 81, "source": "DEMO"},
            "vesc_c": {"ts_ms": ts, "rpm": 120.0, "duty": 0.04, "fault": 0, "motor_a": 1.1},
            "vesc_d": {"ts_ms": ts, "rpm": 0.0, "duty": 0.0, "fault": 3},
        })
        battery = state["telemetry"]["data"]["battery"]
        self.assertEqual(battery["voltage_v"], 47.6)
        self.assertEqual(battery["soc_pct"], 81)
        self.assertEqual(battery["status"], "OK")
        self.assertEqual(state["power"]["battery"]["status"], "OK")
        self.assertEqual(state["power"]["battery"]["voltage_v"], 47.6)
        self.assertFalse(state["power"]["battery"]["live_confirmed"])
        self.assertEqual(state["telemetry"]["data"]["vesc_c"]["status"], "ACTIVE")
        self.assertEqual(state["telemetry"]["data"]["vesc_d"]["status"], "FAULT")
        self.assertEqual(state["power"]["vesc_d"]["fault"], 3)

    def test_incomplete_battery_stays_unknown(self):
        ts = self.t + 50
        state = self.frame({
            "battery": {"ts_ms": ts, "temp_c": 29.4},
            "vesc_c": {"ts_ms": ts, "voltage_v": 48.1, "battery_a": 0.4, "fault": 0},
        })
        self.assertEqual(state["telemetry"]["data"]["battery"]["status"], "UNKNOWN")
        self.assertIsNone(state["telemetry"]["data"]["battery"].get("voltage_v"))
        self.assertEqual(state["power"]["battery"]["status"], "UNKNOWN")
        self.assertNotEqual(state["power"]["battery"].get("voltage_v"), 48.1)

    def test_stale_sources_are_stale(self):
        ts = self.t + 50
        self.frame({
            "battery": {"ts_ms": ts, "voltage_v": 47.6, "soc_pct": 80},
            "vesc_c": {"ts_ms": ts, "rpm": 0, "duty": 0, "fault": 0},
        })
        self.t += 501
        state = self.call("state")
        self.assertEqual(state["power"]["battery"]["status"], "STALE")
        self.assertEqual(state["power"]["vesc_c"]["status"], "STALE")
        self.assertEqual(state["telemetry"]["data"]["battery"]["voltage_v"], 47.6)

    def test_independent_fault_stale_unknown_contract_on_both_endpoints(self):
        ts = self.t + 50
        state = self.frame({
            "battery": {"ts_ms": ts, "voltage_v": 47.6, "fault": 1},
            "vesc_c": {"ts_ms": ts, "rpm": 0, "duty": 0, "fault": 0},
            "vesc_d": {"ts_ms": ts - 501, "rpm": 0, "duty": 0, "fault": 0},
        })
        telemetry = self.call("telemetry")
        self.assertEqual(state["power"], telemetry["power"])
        for view in (state, telemetry):
            self.assertEqual(view["power"]["battery"]["status"], "FAULT")
            self.assertEqual(view["power"]["vesc_c"]["status"], "IDLE")
            self.assertEqual(view["power"]["vesc_d"]["status"], "STALE")
        # A fresh frame with only VESC D must not preserve earlier data from
        # battery or C and must not derive battery voltage from D.
        self.frame({"vesc_d": {"ts_ms": self.t + 50, "voltage_v": 48.2,
                               "rpm": 0, "duty": 0, "fault": 0}})
        for endpoint in ("state", "telemetry"):
            power = self.call(endpoint)["power"]
            self.assertEqual(power["battery"]["status"], "UNKNOWN")
            self.assertNotIn("voltage_v", power["battery"])
            self.assertEqual(power["vesc_c"]["status"], "UNKNOWN")
            self.assertEqual(power["vesc_d"]["status"], "IDLE")

    def test_frontend_measurement_fields_remain(self):
        ts = self.t + 50
        state = self.frame({
            "battery": {"ts_ms": ts, "voltage_v": 48.2, "current_a": 0.4, "power_w": 19.2,
                        "soc_pct": 86.0, "temp_c": 29.4},
            "vesc_c": {"ts_ms": ts, "duty": 0.0, "rpm": 0.0, "motor_a": 0.2, "battery_a": 0.2,
                       "temp_c": 34.1, "fault": 0, "voltage_v": 48.1},
        })
        battery = state["telemetry"]["data"]["battery"]
        vesc = state["telemetry"]["data"]["vesc_c"]
        for key in ("voltage_v", "current_a", "power_w", "soc_pct", "temp_c", "fresh", "age_ms"):
            self.assertIn(key, battery)
        for key in ("duty", "rpm", "motor_a", "battery_a", "temp_c", "fault", "voltage_v", "fresh"):
            self.assertIn(key, vesc)


if __name__ == "__main__":
    unittest.main()
