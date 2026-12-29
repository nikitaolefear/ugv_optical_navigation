import json
import unittest
from pathlib import Path

from owner_readonly.mapper import FrameRejected, map_owner_snapshots

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "day44_hold_only.json").read_text(encoding="utf-8"))


class Mapper(unittest.TestCase):
    def test_hold_only_fixture_maps_physical_fields(self):
        frame = map_owner_snapshots(
            telemetry=FIXTURE["telemetry"],
            production_stop=FIXTURE["production_stop"],
            diagnostics=FIXTURE["owner_diagnostics"],
            externalnav=FIXTURE["externalnav"],
            ts_ms=123456,
        )
        self.assertEqual(frame["transport"], "LIVE_READONLY")
        self.assertFalse(frame["armed"])
        self.assertFalse(frame["stopped"])
        self.assertFalse(frame["safe"])
        self.assertTrue(frame["inhibit"])
        self.assertEqual(frame["brake"], "APPLY")
        self.assertEqual((frame["pwm_l_us"], frame["pwm_r_us"]), (999, 999))
        self.assertIsNone(frame["speed_mps"])
        self.assertIsNone(frame["position_m"])
        self.assertFalse(frame["localized"])
        self.assertEqual(frame["data"]["battery"]["voltage_v"], 63.25)
        self.assertEqual(frame["data"]["vesc_c"]["vesc_id"], 2)
        self.assertEqual(frame["data"]["vesc_d"]["vesc_id"], 1)
        self.assertNotEqual(frame["data"]["battery"]["voltage_v"], None)
        self.assertEqual(frame["data"]["safety"]["hold_only"], True)
        self.assertTrue(frame["data"]["pixhawk"]["ekf3"])
        self.assertEqual(frame["data"]["externalnav"]["tx_enabled"], False)
        self.assertEqual(frame["data"]["brakes"]["pwm_is_proof"], False)

    def test_vesc_voltage_does_not_fill_missing_battery(self):
        telemetry = json.loads(json.dumps(FIXTURE["telemetry"]))
        telemetry["voltage_v"] = {"state": "UNKNOWN", "value": None}
        frame = map_owner_snapshots(
            telemetry=telemetry,
            production_stop=FIXTURE["production_stop"],
            diagnostics=FIXTURE["owner_diagnostics"],
            ts_ms=1,
        )
        self.assertNotIn("battery", frame["data"])
        self.assertEqual(frame["data"]["vesc_c"]["voltage_v"], 63.25)

    def test_vesc_fault_is_preserved(self):
        telemetry = json.loads(json.dumps(FIXTURE["telemetry"]))
        telemetry["vesc_rtdata"]["left"]["fault_code"] = 12
        frame = map_owner_snapshots(
            telemetry=telemetry,
            production_stop=FIXTURE["production_stop"],
            diagnostics=FIXTURE["owner_diagnostics"],
            ts_ms=1,
        )
        self.assertEqual(frame["data"]["vesc_c"]["fault"], 12)
        self.assertEqual(frame["data"]["battery"]["voltage_v"], 63.25)

    def test_missing_stop_is_rejected(self):
        stop = dict(FIXTURE["production_stop"])
        del stop["stop_latch"]
        with self.assertRaises(FrameRejected):
            map_owner_snapshots(telemetry=FIXTURE["telemetry"], production_stop=stop, ts_ms=1)

    def test_missing_physical_power_reports_reason_not_measurements(self):
        telemetry = dict(FIXTURE["telemetry"], voltage_v={"state": "UNKNOWN"},
                         voltage_diagnostics={
                             "BATTERY_STATUS": {"received": False, "reason": "NOT_RECEIVED"},
                             "SYS_STATUS": {"received": True, "reason": "NON_POSITIVE_VOLTAGE",
                                            "age_s": 0.499, "voltage_battery_mv": 0}},
                         vesc_rtdata={"frame_count": 0, "rtdata_count": 0,
                                      "can_forward_required": True})
        data = map_owner_snapshots(telemetry=telemetry,
                                   production_stop=FIXTURE["production_stop"])["data"]
        self.assertNotIn("battery", data)
        self.assertNotIn("vesc_c", data)
        self.assertNotIn("vesc_d", data)
        diag = data["power_diagnostics"]
        self.assertEqual(diag["BATTERY_STATUS"]["reason"], "NOT_RECEIVED")
        self.assertEqual(diag["SYS_STATUS"]["age_ms"], 499)
        self.assertNotIn("voltage_battery_mv", diag["SYS_STATUS"])
        self.assertEqual(diag["vesc_rtdata"]["rtdata_count"], 0)

    def test_explicit_speed_and_esc_freshness(self):
        telemetry = dict(FIXTURE["telemetry"], speed_mps={"state": "FRESH", "value": 0})
        group = dict(matches_current_autopilot=True, message_type="ESC_TELEMETRY_1_TO_4",
                     age_s=0.1, state="FRESH", controllers=[
                         dict(esc_number=2, voltage_v=68.31, current_a=1.25, rpm=320, temperature_c=0)])
        telemetry["esc_diagnostics"] = {"groups": [group]}
        def frame():
            return map_owner_snapshots(telemetry=telemetry, production_stop=FIXTURE["production_stop"])
        self.assertEqual(frame()["speed_mps"], 0)
        self.assertTrue(frame()["stopped"])
        self.assertEqual(frame()["data"]["esc"]["channels"][0]["voltage_v"], 68.31)
        self.assertEqual(frame()["data"]["esc"]["channels"][0]["current_a"], 1.25)
        self.assertIsNone(frame()["data"]["esc"]["channels"][0]["temperature_c"])
        group["state"] = telemetry["speed_mps"]["state"] = "STALE"
        self.assertIsNone(frame()["speed_mps"])
        self.assertIsNone(frame()["data"]["esc"]["channels"][0]["voltage_v"])
        self.assertIsNone(frame()["data"]["esc"]["channels"][0]["rpm"])


if __name__ == "__main__":
    unittest.main()
