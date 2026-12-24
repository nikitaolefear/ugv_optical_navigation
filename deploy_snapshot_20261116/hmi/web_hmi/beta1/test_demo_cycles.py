"""Memory-only API tests; no physical Owner."""
import json
import tempfile
import unittest
from pathlib import Path
from . import create_app


class DemoCycles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.profile = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8-sig"))
        self.tokens = {k: k * 4 for k in ("operator", "engineer", "simulator")}
        self.t = 10000
        self.f = dict(transport="DEMO", armed=False, stopped=True, safe=True, localized=True,
                      oriented=True, position_m=0, speed_mps=0, inhibit=False,
                      watchdog_ok=True, estop=False, brake="APPLY", data={})
        self.open(True)

    def open(self, enabled, transport="DEMO", suffix="main"):
        app = create_app(self.profile, self.tokens, Path(self.tmp.name) / suffix,
                         transport, enable_demo_cycles=enabled)
        app.testing = True
        self.client = app.test_client()
        self.c, _, close = app.extensions["beta1"]
        self.addCleanup(close)
        self.c.clock = lambda: self.t

    def call(self, endpoint, body=None, status=200, role="operator"):
        r = self.client.open("/api/beta1/" + endpoint,
                             method="GET" if body is None else "POST",
                             headers={"Authorization": "Bearer " + self.tokens[role]}, json=body)
        self.assertEqual(r.status_code, status, r.data[:200])
        return r.json

    def frame(self, ack=None, **changes):
        self.t += 50
        self.f.update(changes, ts_ms=self.t)
        obj = self.f.copy()
        if ack:
            obj["ack"] = dict(id=ack["id"], ok=True)
        self.call("owner/frame", obj, role="simulator")

    def cmd(self, action, status=202):
        return self.call("commands", {"action": action}, status)

    def plan(self, repeats=2, target=2.5, status=200):
        return self.call("cycle/plan", dict(map_id=self.profile["map_id"],
                                          target_m=target, repeats=repeats), status)

    def start(self):
        self.frame()
        self.plan()
        self.cmd("START", 409)
        self.frame(self.cmd("ARM"), armed=True)
        self.assertEqual(self.call("state")["cycle"]["status"], "READY")
        self.frame(self.cmd("START"), brake="RELEASE")

    def arrive(self, target):
        self.frame(position_m=target)
        p = self.call("state")["pending"]
        self.assertEqual(p["action"], "COMPLETE")
        self.assertFalse(self.call("state")["traction_allowed"])
        self.frame(p, brake="APPLY")
        return p

    def test_one_start_two_cycles(self):
        self.start()
        for index, target in enumerate((2.5, 0, 2.5, 0)):
            self.arrive(target)
            state = self.call("state")
            self.assertEqual(state["cycle"]["completed"], (index + 1) // 2)
            if index < 3:
                pending = state["pending"]
                self.assertEqual(pending["action"], "START")
                self.assertFalse(state["traction_allowed"])
                self.assertTrue(state["telemetry"]["stopped"])
                self.assertEqual(state["confirmed_brake"], "APPLY")
                self.frame(pending, brake="RELEASE")
            else:
                self.assertIsNone(state["pending"])
                self.assertEqual(state["phase"], "COMPLETE")
                self.assertEqual(state["cycle"]["status"], "COMPLETE")
                self.assertFalse(state["traction_allowed"])
                self.assertEqual(state["confirmed_brake"], "APPLY")
        self.cmd("START", 409)

    def test_stop_supersedes_next_leg_and_old_ack(self):
        self.start()
        self.arrive(2.5)
        old = self.call("state")["pending"]
        stop = self.cmd("STOP")
        self.frame(old, brake="APPLY")
        self.assertEqual(self.call("state")["pending"]["id"], stop["id"])
        self.frame(stop, brake="APPLY")
        state = self.call("state")
        self.assertEqual(state["cycle"]["status"], "STOPPED")
        self.assertEqual(state["cycle"]["completed"], 0)
        d = state["stop_diagnostic"]
        self.assertEqual(d["reason"], "STOP")
        self.assertEqual(d["pending_action"], "START")
        self.assertEqual(d["cycle"], dict(completed=0, repeats=2, leg="RETURN"))
        self.assertTrue(state["stop"])
        self.cmd("START", 409)
        self.cmd("RESUME", 409)
        self.frame()
        self.assertIsNone(self.call("state")["pending"])

    def test_cycle_interlock_records_rejection_code(self):
        self.start()
        self.frame(position_m=2.5)
        p = self.call("state")["pending"]
        self.assertEqual(p["action"], "COMPLETE")
        self.frame(p, brake="APPLY", pwm_l_us=999, pwm_r_us=1000)
        state = self.call("state")
        self.assertTrue(state["stop"])
        self.assertFalse(state["traction_allowed"])
        d = state["stop_diagnostic"]
        self.assertEqual(d["reason"], "cycle_interlock")
        self.assertEqual(d["rejection_code"], "no_permit")
        self.assertEqual((d["pwm_l_us"], d["pwm_r_us"]), (999, 1000))

    def test_invalid_plan_and_home_gate(self):
        self.frame()
        for repeats in (0, 21, True, 1.5):
            self.plan(repeats=repeats, status=400)
        self.plan(target=0, status=400)
        self.frame(position_m=1)
        self.plan(status=409)
        self.frame(position_m=0)
        self.plan()
        self.frame(self.cmd("ARM"), armed=True)
        self.frame(position_m=1)
        self.cmd("START", 409)

    def test_cancel_and_link_loss_do_not_resume(self):
        self.start()
        self.frame(self.cmd("CANCEL"), brake="APPLY")
        self.assertEqual(self.call("state")["cycle"]["status"], "CANCELLED")
        self.cmd("START", 409)
        self.plan()
        self.frame(self.cmd("START"), brake="RELEASE")
        self.t += 501
        self.frame()
        self.assertEqual(self.call("state")["cycle"]["status"], "STOPPED")
        self.cmd("RESUME", 409)

    def test_pause_requires_explicit_resume(self):
        self.start()
        self.frame(self.cmd("PAUSE"), brake="APPLY")
        state = self.call("state")
        self.assertEqual(state["phase"], "PAUSED")
        self.assertEqual(state["cycle"]["completed"], 0)
        self.frame()
        self.assertIsNone(self.call("state")["pending"])
        self.assertFalse(self.call("state")["traction_allowed"])
        self.frame(self.cmd("RESUME"), brake="RELEASE")
        self.assertEqual(self.call("state")["phase"], "RUNNING")

    def test_restart_never_restores_cycle(self):
        self.start()
        self.open(True)
        state = self.call("state")
        self.assertIsNone(state["cycle"])
        self.assertTrue(state["stop"])
        self.assertFalse(state["traction_allowed"])
        self.assertEqual(state["pending"]["action"], "STOP")

    def test_feature_opt_in_and_non_demo(self):
        self.open(False, suffix="disabled")
        self.assertNotIn("cycle_supported", self.call("state"))
        self.plan(status=503)
        self.open(True, transport="LIVE", suffix="live")
        self.plan(status=503)


if __name__ == "__main__":
    unittest.main()
