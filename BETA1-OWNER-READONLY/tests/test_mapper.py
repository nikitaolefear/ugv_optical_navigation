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
        self.assertTrue(frame["stopped"])
        self.assertFalse(frame["safe"])
        self.assertTrue(frame["inhibit"])
        self.assertEqual(frame["brake"], "APPLY")
        self.assertEqual((frame["pwm_l_us"], frame["pwm_r_us"]), (999, 999))
        self.assertEqual(frame["speed_mps"], 0)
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


if __name__ == "__main__":
    unittest.main()
