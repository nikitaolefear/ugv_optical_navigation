import json
import unittest
from pathlib import Path

from beta1_simulator.plant import Plant
from beta1_simulator.telemetry import build_frame

PROFILE = json.loads((Path(__file__).resolve().parents[1] / "profile_corridor_25m.json").read_text(encoding="utf-8"))


class PlantTests(unittest.TestCase):
    def setUp(self):
        self.clock = {"ms": 1_000_000}
        self.plant = Plant(PROFILE, clock=lambda: self.clock["ms"])

    def advance(self, seconds, request):
        steps = int(seconds / 0.05)
        for _ in range(steps):
            self.clock["ms"] += 50
            self.plant.apply_request(request)
            self.plant.tick(0.05)

    def test_home_and_markers(self):
        self.assertEqual(PROFILE["markers"][0]["m"], 0.0)
        self.assertEqual(PROFILE["markers"][4]["m"], 10.0)
        self.assertEqual(PROFILE["max_m"], 25)

    def test_forward_accel_and_stop(self):
        req = {
            "pending": {"id": "a1", "action": "ARM"},
            "stop": False, "service": False, "brake": "APPLY",
            "traction_allowed": False, "velocity_mps": 0,
        }
        self.advance(0.1, req)
        self.assertTrue(self.plant.consume_ack()["ok"])
        req = {
            "pending": {"id": "s1", "action": "START"},
            "stop": False, "service": False, "brake": "RELEASE",
            "traction_allowed": False, "velocity_mps": 0,
        }
        self.advance(0.1, req)
        self.assertTrue(self.plant.consume_ack()["ok"])
        req = {
            "pending": None, "stop": False, "service": False, "brake": "RELEASE",
            "traction_allowed": True, "velocity_mps": 0.5,
        }
        self.advance(1.0, req)
        self.assertGreater(self.plant.position_m, 0.1)
        self.assertGreater(self.plant.speed_mps, 0.1)
        req["traction_allowed"] = False
        req["velocity_mps"] = 0
        req["brake"] = "APPLY"
        self.advance(1.2, req)
        self.assertTrue(self.plant.stopped())
        self.assertEqual(self.plant.speed_mps, 0.0)

    def test_reverse_only_after_full_stop(self):
        self.plant.armed = True
        self.plant.hold = False
        self.plant.brake = "RELEASE"
        self.plant.speed_mps = 0.4
        req = {
            "pending": None, "stop": False, "service": False, "brake": "RELEASE",
            "traction_allowed": True, "velocity_mps": -0.3,
        }
        self.advance(0.2, req)
        self.assertGreaterEqual(self.plant.speed_mps, 0.0)

    def test_service_blocks_traction(self):
        self.plant.armed = False
        self.plant.service = True
        self.plant.brake = "RELEASE"
        req = {
            "pending": None, "stop": False, "service": True, "brake": "RELEASE",
            "traction_allowed": True, "velocity_mps": 0.5,
        }
        self.advance(0.5, req)
        self.assertEqual(self.plant.position_m, 0.0)
        self.assertTrue(self.plant.stopped())

    def test_stop_no_auto_resume(self):
        self.plant.armed = True
        self.plant.hold = False
        self.plant.brake = "RELEASE"
        req = {
            "pending": {"id": "st1", "action": "STOP"},
            "stop": True, "service": False, "brake": "APPLY",
            "traction_allowed": True, "velocity_mps": 0.5,
        }
        self.advance(0.3, req)
        self.assertTrue(self.plant.stop_latched)
        req = {
            "pending": None, "stop": True, "service": False, "brake": "RELEASE",
            "traction_allowed": True, "velocity_mps": 0.5,
        }
        pos = self.plant.position_m
        self.advance(0.5, req)
        self.assertEqual(self.plant.position_m, pos)
        self.assertTrue(self.plant.stopped())

    def test_reset_clears_stop_without_arm_or_release(self):
        self.plant.armed = False
        req = {
            "pending": {"id": "st2", "action": "STOP"},
            "stop": True, "service": False, "brake": "APPLY",
            "traction_allowed": False, "velocity_mps": 0,
        }
        self.advance(0.2, req)
        self.assertTrue(self.plant.consume_ack()["ok"])
        self.assertTrue(self.plant.stop_latched)
        req = {
            "pending": {"id": "rs1", "action": "RESET"},
            "stop": True, "service": False, "brake": "APPLY",
            "traction_allowed": False, "velocity_mps": 0,
        }
        self.advance(0.2, req)
        # Backend still reports stop=True until RESET ACK is confirmed.
        self.advance(0.2, req)
        ack = self.plant.consume_ack()
        self.assertTrue(ack["ok"])
        self.assertFalse(self.plant.stop_latched)
        self.assertFalse(self.plant.armed)
        self.assertEqual(self.plant.brake, "APPLY")
        self.assertTrue(self.plant.hold)
        req = {
            "pending": None, "stop": False, "service": False, "brake": "APPLY",
            "traction_allowed": False, "velocity_mps": 0,
        }
        self.advance(0.2, req)
        self.assertFalse(self.plant.stop_latched)
        self.assertFalse(self.plant.armed)
        self.assertEqual(self.plant.brake, "APPLY")
        req = {
            "pending": {"id": "st3", "action": "STOP"},
            "stop": True, "service": False, "brake": "APPLY",
            "traction_allowed": False, "velocity_mps": 0,
        }
        self.advance(0.2, req)
        self.assertTrue(self.plant.stop_latched)

    def test_frame_is_demo(self):
        frame = build_frame(self.plant, ts_ms=123)
        self.assertEqual(frame["transport"], "DEMO")
        self.assertTrue(frame["demo"])
        self.assertIn("vesc_c", frame["data"])
        self.assertIn("vesc_d", frame["data"])
        self.assertEqual(frame["data"]["battery"]["source"], "DEMO")
        self.assertTrue(all(isinstance(item, int) for item in frame["data"]["camera"]["markers"]))
        self.assertEqual(frame["data"]["externalnav"]["position_m"], frame["position_m"])
        self.assertEqual(frame["data"]["wifi"]["rssi"], frame["data"]["wifi"]["rssi_dbm"])
        self.assertIs(frame["data"]["mavlink"]["command_ack"], True)
        for source in (
            "battery", "vesc_c", "vesc_d", "externalnav", "camera", "pi", "pixhawk",
            "can", "mavlink", "elrs", "wifi", "owner", "safety", "traction", "brakes",
        ):
            self.assertIn(source, frame["data"])
            self.assertEqual(frame["data"][source]["source"], "DEMO")


if __name__ == "__main__":
    unittest.main()
