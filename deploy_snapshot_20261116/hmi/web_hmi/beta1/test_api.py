import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from . import create_app


class API(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.profile = json.loads(Path(__file__).with_name("demo.json").read_text(encoding="utf-8-sig"))
        self.tokens = {k:k*4 for k in ("operator", "engineer", "simulator")}
        self.root = tmp.name
        self.t = 10000
        self.open()
        self.m = dict(name="test", map_id=self.profile["map_id"], type="GO_TO_DISTANCE", m=8)
        self.f = dict(transport="DEMO", armed=False, stopped=True, safe=True, localized=True,
                      oriented=True, position_m=10, speed_mps=0, inhibit=False, watchdog_ok=True,
                      estop=False, brake="APPLY", data={})

    def open(self, mode="DEMO"):
        app = create_app(self.profile, self.tokens, self.root, mode)
        app.testing = True
        self.client = app.test_client()
        self.c, self.j, self.close = app.extensions["beta1"]
        self.c.clock = lambda: self.t
        self.addCleanup(self.close)

    def call(self, url, body=None, status=200, role="operator", method=None):
        r = self.client.open("/api/beta1/"+url, method=method or ("GET" if body is None else "POST"),
              headers={"Authorization":"Bearer "+self.tokens.get(role, "")}, json=body)
        self.assertEqual(r.status_code, status, r.data[:200])
        return r.json if r.is_json else r.data

    def frame(self, p=None, **changes):
        self.t += 50
        self.f.update(changes, ts_ms=self.t)
        obj = self.f.copy()
        if p:
            obj["ack"] = dict(id=p["id"], ok=True)
        self.call("owner/frame", obj, role="simulator")

    def cmd(self, a, status=202):
        return self.call("commands", dict(action=a), status)

    def start(self):
        self.frame()
        self.call("plan", self.m)
        self.cmd("START", 409)
        p = self.cmd("ARM")
        self.assertFalse(self.call("state")["armed"])
        self.frame(p, armed=True)
        self.assertFalse(self.call("state")["traction_allowed"])
        self.frame(self.cmd("START"), brake="RELEASE")

    def test_navigation(self):
        self.frame()
        plan = self.call("plan", self.m)
        self.assertEqual((plan["direction"], plan["nearest_id"], plan["offset_m"]), ("BACKWARD",90,.5))
        self.call("plan", dict(self.m, m=16), 400)
        m = dict(self.m, type="RETURN_HOME")
        del m["m"]
        self.assertEqual(self.call("plan", m)["target_m"], 0)
        self.assertEqual(self.call("plan", dict(m,type="GO_TO_MARKER",marker_id=12))["target_m"],2.5)
        self.frame(oriented=False)
        self.assertIsNone(self.call("state")["plan"]["direction"])

    def test_motion(self):
        self.start()
        self.assertLess(self.call("state")["velocity_mps"],0)
        self.frame(self.cmd("PAUSE"), brake="APPLY")
        self.frame(stopped=False,speed_mps=.1)
        self.cmd("RESUME",409)
        self.frame(stopped=True,speed_mps=0)
        self.frame(self.cmd("RESUME"), brake="RELEASE")
        self.frame(position_m=8)
        p = self.call("owner/request",role="simulator")["pending"]
        self.assertEqual(p["action"], "COMPLETE")
        self.frame(p, brake="APPLY")
        self.assertEqual(self.call("state")["phase"], "COMPLETE")
        self.cmd("START",409)
        self.j.queue.join()
        self.assertEqual(self.call("state")["stats"]["distance_m"],2)

    def test_loss(self):
        self.start()
        self.t += 501
        self.frame()
        self.assertTrue(self.call("state")["stop"])
        self.cmd("RESUME",409)

    def test_overshoot(self):
        self.start()
        self.frame(position_m=7, stopped=False,speed_mps=-.1)
        self.assertTrue(self.call("state")["stop"])

    def test_cancel(self):
        self.start()
        self.frame(self.cmd("CANCEL"), brake="APPLY")
        self.assertEqual(self.call("state")["phase"], "CANCELLED")
        self.frame(self.cmd("DISARM"), armed=False)
        self.assertFalse(self.call("state")["armed"])

    def test_service(self):
        self.frame()
        self.frame(self.cmd("SERVICE_ON"),brake="RELEASE",pwm_l_us=1200,pwm_r_us=1300)
        self.assertEqual(self.call("state")["pwm_us"],"MISMATCH")
        self.cmd("ARM",409)
        self.frame(self.cmd("APPLY"),brake="APPLY")
        old = self.cmd("RELEASE")
        stop = self.cmd("STOP")
        self.frame(old)
        self.assertEqual(self.call("state")["pending"],stop)
        self.frame(stop)
        blocked = self.cmd("RELEASE",409)
        self.assertEqual(blocked["error"]["code"], "stop_latched")
        self.frame(self.cmd("SERVICE_OFF"))
        self.assertFalse(self.call("state")["service"])

    def test_stop_reset_then_service_without_arm(self):
        self.frame()
        stop = self.cmd("STOP")
        self.frame(stop)
        state = self.call("state")
        self.assertTrue(state["stop"])
        self.assertEqual(state["phase"], "STOPPED")
        self.assertFalse(state["armed"])
        blocked = self.call("commands", dict(action="SERVICE_ON"), 409)
        self.assertEqual(blocked["error"]["code"], "stop_latched")
        reset = self.cmd("RESET")
        self.assertEqual(self.call("state")["armed"], False)
        self.frame(reset, armed=False, brake="APPLY")
        state = self.call("state")
        self.assertFalse(state["stop"])
        self.assertFalse(state["armed"])
        self.assertFalse(state["service"])
        self.assertEqual(state["confirmed_brake"], "APPLY")
        self.assertFalse(state["traction_allowed"])
        self.frame(self.cmd("SERVICE_ON"), brake="RELEASE", pwm_l_us=1200, pwm_r_us=1300)
        self.assertTrue(self.call("state")["service"])
        self.frame(self.cmd("RELEASE"), brake="RELEASE")
        self.frame(self.cmd("APPLY"), brake="APPLY")
        self.frame(self.cmd("SERVICE_OFF"))
        state = self.call("state")
        self.assertFalse(state["service"])
        self.assertFalse(state["armed"])
        self.cmd("START", 409)

    def test_library(self):
        saved = self.call("missions", self.m)
        url = "missions/"+saved["id"]
        self.call(url,dict(name="edited",favorite=True),method="PATCH")
        self.call(url+"/copy",{})
        self.call("missions/import", self.call(url+"/export"))
        self.call(url,method="DELETE")
        self.call("missions/import",dict(saved,map_id="wrong"),400)
        self.call("defaults",dict(saved["params"],forward_mps=5),400,method="PUT")
        self.call("defaults",dict(saved["params"],forward_mps=.2),method="PUT")
        self.close()
        self.open()
        self.assertEqual(self.call("state")["defaults"]["forward_mps"],.2)
        self.assertEqual(len(self.call("missions?q=edit")),2)
        self.assertTrue(self.call("logs/operator?category=library"))

    def test_export(self):
        self.frame(data={"pixhawk":{"ts_ms":9900,"statustext":"secret","heartbeat":True}})
        self.j.queue.join()
        self.call("logs/engineering",status=403)
        self.assertIn(b"secret", self.call("logs/engineering?format=jsonl",role="engineer"))
        self.assertIn(b"ts_ms", self.call("logs/operator?format=csv"))
        z = zipfile.ZipFile(io.BytesIO(self.call("logs/engineering?format=zip",role="engineer")))
        self.assertIn(b"heartbeat",z.read("pixhawk.jsonl"))
        for name in z.namelist():
            self.assertNotIn(b"secret",z.read(name))
        self.j.capacity = 2
        for _ in range(4):
            self.frame()
        self.j.queue.join()
        self.assertEqual(len(self.call("logs/engineering",role="engineer")),2)

    def test_negative_ack_and_stop(self):
        self.frame()
        p = self.cmd("ARM")
        self.frame(p, armed=False)
        self.assertFalse(self.call("state")["ack"]["ok"])
        self.assertTrue(self.call("state")["stop"])
        self.frame(self.call("state")["pending"])
        self.frame(self.cmd("ARM"),armed=True)
        self.assertFalse(self.call("state")["traction_allowed"])

    def test_restart(self):
        self.start()
        self.close()
        self.open()
        self.assertEqual(self.call("state")["pending"]["action"], "STOP")
        self.frame(armed=True)
        self.cmd("RESUME",409)
        self.assertFalse(self.call("state")["traction_allowed"])

    def test_fault(self):
        self.start()
        self.frame(watchdog_ok=False, data={"vesc_c":{"ts_ms":9999,"fault":3}})
        self.assertTrue(self.call("state")["stop"])
        self.j.queue.join()
        self.assertTrue(self.call("logs/operator?category=fault"))

    def test_timeout(self):
        self.frame()
        self.cmd("ARM")
        self.t += 2001
        state = self.call("state")
        self.assertEqual(state["ack"]["reason"],"timeout")
        self.assertIsNone(state["armed"])

    def test_stop_diagnostic_first_cause_and_restart(self):
        self.start()
        self.t += 501
        state = self.call("state")
        d = state["stop_diagnostic"]
        self.assertEqual(d["reason"], "lost_permit")
        self.assertEqual(d["phase"], "RUNNING")
        self.assertEqual(d["age_ms"], 501)
        self.assertFalse(d["fresh"])
        self.assertTrue(d["armed"])
        self.assertTrue(d["admitted"])
        self.assertFalse(state["traction_allowed"])
        self.assertEqual(state["brake"], "APPLY")
        self.cmd("STOP")
        self.assertEqual(self.call("telemetry")["stop_diagnostic"], d)
        self.j.queue.join()
        stops = self.call("logs/operator?category=stop")
        self.assertEqual(stops[0]["details"]["diagnostic"], d)
        self.assertNotIn("diagnostic", stops[1]["details"])
        z = zipfile.ZipFile(io.BytesIO(self.call("logs/engineering?format=zip", role="engineer")))
        self.assertTrue(any(r.get("diagnostic") == d for r in
                           map(json.loads, z.read("events.jsonl").splitlines())))
        # Retained incident survives even after the original event rotates.
        self.j.capacity = 1
        self.frame()
        self.j.queue.join()
        self.assertEqual(self.call("logs/operator?category=stop"), [])
        self.close()
        self.open()
        state = self.call("state")
        self.assertEqual(state["stop_diagnostic"]["reason"], "restart")
        self.assertEqual(state["last_stop_diagnostic"], d)
        self.assertFalse(state["traction_allowed"])
        self.close()
        self.open()
        self.assertEqual(self.call("state")["last_stop_diagnostic"], d)

    def test_stop_diagnostic_timeout_and_new_incident(self):
        self.frame()
        self.cmd("ARM")
        self.t += 2001
        d = self.call("state")["stop_diagnostic"]
        self.assertEqual((d["reason"], d["pending_action"], d["pending_age_ms"]),
                         ("timeout", "ARM", 2001))
        self.frame(self.call("state")["pending"], armed=False)
        self.frame(self.cmd("ARM"), armed=True)
        state = self.call("state")
        self.assertIsNone(state["stop_diagnostic"])
        self.assertEqual(state["last_stop_diagnostic"], d)
        self.frame(estop=True)
        state = self.call("state")
        self.assertEqual(state["stop_diagnostic"]["reason"], "estop")
        self.assertTrue(state["stop_diagnostic"]["estop"])
        self.assertFalse(state["traction_allowed"])

    def test_access(self):
        self.call("state",status=401,role="")
        self.call("owner/request",status=403)
        self.call("commands",dict(action="STOP"),403,"simulator")
        self.call("owner/frame",dict(self.f,transport="LIVE"),409,"simulator")
        self.close()
        self.open("LIVE")
        self.call("state",status=503)
