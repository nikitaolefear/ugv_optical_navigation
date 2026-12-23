"""End-to-end in memory, using the existing OwnerClient and authenticated Flask routes."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
SIM = ROOT / "BETA1-SIMULATOR"
sys.path[:0] = [str(SIM), str(ROOT / "deploy_snapshot_20261116/hmi/web_hmi")]
from beta1 import create_app
from beta1_simulator.owner_client import OwnerClient
from beta1_simulator.plant import Plant

BASE = "/api/beta1"
ENG = "/engineering/brakes/"
PROFILE = json.loads((SIM / "profile_corridor_25m.json").read_text())


class Brakes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tokens = {role: uuid4().hex for role in ("operator", "engineer", "simulator")}
        self.t = 100000
        self.boot()
        self.owner()
        self.step()

    def boot(self, mode="DEMO"):
        app = create_app(PROFILE, self.tokens, self.tmp.name, mode)
        app.testing = True
        self.web = app.test_client()
        self.c, self.journal, self.close = app.extensions["beta1"]
        self.addCleanup(self.close)
        self.c.clock = lambda: self.t

    def owner(self):
        self.p = Plant(PROFILE, lambda: self.t)
        self.o = OwnerClient(self.p, backend="offline", token="")
        self.o._get = lambda path: self.http(path[len(BASE):], role="simulator")
        self.o._post = lambda path, body: self.http(path[len(BASE):], body, role="simulator")

    def step(self, count=1):
        for _ in range(count):
            self.t += 50
            with patch("time.time", return_value=self.t/1000):
                self.o.step()

    def http(self, path, b=None, status=200, role="engineer"):
        method = "GET" if b is None else "PUT" if path.endswith("calibration") else "POST"
        r = self.web.open(BASE+path, method=method, json=b,
                          headers={"Authorization": "Bearer "+self.tokens.get(role, "")})
        self.assertEqual(r.status_code, status, (path, r.data[:250]))
        return r.json

    def state(self):
        return self.http(ENG+"state")

    def op(self, action, status=202):
        return self.http("/commands", dict(action=action), status, "operator")

    def send(self, action="RELEASE", side="BOTH", rev=1, status=202, key=None, **kw):
        body = dict(request_id=key or uuid4().hex, revision=rev, action=action, channel=side, **kw)
        return self.http(ENG+"commands", body, status)

    def complete(self, *args, **kwargs):
        p = self.send(*args, **kwargs)
        self.step()
        s = self.state()
        self.assertTrue(s["ack"]["ok"], s)
        self.assertEqual(s["ack"]["id"], p["id"])
        self.assertIsNone(s["pending"])
        self.assertFalse(self.http("/state")["traction_allowed"])
        return s

    def pwm(self, l, r):
        s = self.state()
        for k, v in zip("LR", (l, r)):
            self.assertEqual(s[k]["reported_us"], v)
            self.assertEqual(s[k]["mechanical_state"], "UNKNOWN")

    def save(self, status=200, **updates):
        v = dict(min_us=800, max_us=2100, step_us=5, tolerance_us=2,
                 apply_us=950, release_us=1900)
        b = dict(expected_revision=1, reason="test", L=v,
                 R=dict(v, apply_us=1100, release_us=1800, tolerance_us=1))
        self.http(ENG+"calibration", dict(b, **updates), status)

    def test_shared_independent(self):
        for side, pair in [("L",(2000,999)), ("R",(999,2000)), ("BOTH",(2000,2000))]:
            s = self.complete("RELEASE", side)
            self.assertFalse(s["mismatch"])
            self.pwm(*pair)
            self.complete("APPLY", side)
            self.pwm(999,999)
        self.assertFalse(self.state()["active"])

    def test_position_ack(self):
        req = self.send("POSITION","L",pwm_us=1500)
        s = self.state()
        self.assertEqual(s["L"]["target_us"],1500)
        self.pwm(999,999)
        self.assertEqual(s["pending"]["id"], req["id"])
        self.step()
        self.pwm(1500,999)
        self.assertTrue(self.state()["ack"]["ok"])
        self.complete("POSITION",pwm_us=1200)
        for d in [1,5,10,50,-50,-10,-5,-1]:
            self.complete("NUDGE","R",delta_us=d)
        self.pwm(1200,1200)

    def test_invalid(self):
        for v in [True,None,1.1,998,2001,"1100"]:
            self.send("POSITION",pwm_us=v,status=400)
        for v in [0,2,100,-1]:
            self.send("NUDGE",delta_us=v,status=400)
        self.send("APPLY","X",status=400)
        self.send("STOP",status=400)
        self.send("POSITION",status=400)
        self.send("APPLY",value=1,status=400)
        self.send(rev=2,status=409)
        self.assertFalse(self.state()["active"])

    def test_replay(self):
        self.send(key="same")
        self.send(key="same",status=409)
        self.step()
        self.send("APPLY",key="same",status=409)
        self.pwm(2000,2000)
        self.close()
        self.boot()
        self.step()
        self.assertEqual(self.send(key="same",status=409)["error"]["code"],"duplicate_request")

    def test_roles(self):
        for role, code in [("operator",403),("simulator",403),("none",401)]:
            for path, body in [("commands",{}),("state",None),("calibration",None),("calibration",{})]:
                self.http(ENG+path,body,code,role)
        self.op("ENGINEERING",400)
        self.close()
        self.boot("LIVE")
        self.http(ENG+"state",status=503)
        self.send(status=503)

    def test_calibration(self):
        self.save()
        self.step(3)
        self.pwm(999,999)
        self.assertTrue(self.state()["apply_required"])
        self.send(rev=2,status=409)
        self.save(status=409)
        cal = self.http(ENG+"calibration")
        self.assertEqual(cal["L"]["engineer_id"],"engineer")
        self.assertEqual(cal["R"]["revision"],2)
        self.complete("APPLY",rev=2)
        self.pwm(950,1100)
        self.assertIsNone(self.http("/state")["pwm_us"])
        self.assertFalse(self.state()["mismatch"])
        self.complete("RELEASE",rev=2)
        self.pwm(1900,1800)
        self.complete("APPLY",rev=2)
        self.close()
        self.boot()
        self.step(3)
        self.assertEqual(cal,self.http(ENG+"calibration"))
        self.pwm(950,1100)

    def test_invalid_calibration(self):
        for updates in [dict(min_us=1600), dict(step_us=7), dict(tolerance_us=-1),
                        dict(max_us=1800), dict(apply_us=1900), dict(release_us=False)]:
            v = dict(min_us=800,max_us=2100,step_us=5,apply_us=950,release_us=1900)
            self.save(status=400,L=dict(v,**updates))
        self.assertEqual(self.http(ENG+"calibration")["revision"],1)

    def test_stop(self):
        self.complete()
        req = self.send("POSITION","R",pwm_us=1350)
        self.op("STOP")
        self.step()
        self.pwm(999,999)
        s = self.state()
        self.assertFalse(s["active"])
        self.assertFalse(s["ack"]["ok"])
        self.assertEqual(s["ack"]["id"],req["id"])
        self.send(status=409)

    def test_link(self):
        self.complete()
        self.p.set_fault("link_loss",True)
        self.step()
        self.assertEqual(self.p.brake,"APPLY")
        self.step(12)
        self.assertFalse(self.state()["fresh"])
        self.send(status=503)
        self.p.set_fault("link_loss",False)
        self.step(5)
        self.pwm(999,999)
        self.assertTrue(self.state()["stop"])

    def test_short_link_before_execution(self):
        self.send()
        self.p.set_fault("link_loss",True)
        self.step()
        self.p.set_fault("link_loss",False)
        self.step(3)
        self.pwm(999,999)
        self.assertFalse(self.state()["ack"]["ok"])

    def test_owner_restart(self):
        self.complete()
        self.owner()
        self.step(4)
        self.pwm(999,999)
        self.assertTrue(self.state()["stop"])

    def test_backend_restart(self):
        self.complete()
        self.close()
        self.boot()
        self.step(3)
        self.pwm(999,999)
        self.assertTrue(self.state()["stop"])

    def test_interlocks(self):
        self.complete()
        for action in ("ARM","START","RESUME","SERVICE_ON"):
            self.op(action,409)
        self.complete("APPLY")
        self.op("ARM")
        self.step()
        self.send(status=409)
        self.op("DISARM")
        self.step()
        self.p.rc_traction_allowed = True
        self.step()
        self.send(status=409)
        self.save(409)
        self.p.rc_traction_allowed = False
        self.p.speed_mps = .5
        self.step()
        self.send(status=409)

    def test_service(self):
        self.save()
        self.complete("APPLY",rev=2)
        self.op("SERVICE_ON")
        self.step()
        self.pwm(1900,1800)
        self.send(rev=2,status=409)
        self.p.set_fault("link_loss",True)
        self.step(20)
        self.p.set_fault("link_loss",False)
        self.step(4)
        self.pwm(1900,1800)
        self.op("SERVICE_OFF")
        self.step()
        self.pwm(950,1100)

    def test_tolerance(self):
        self.save()
        self.complete("APPLY",rev=2)
        self.complete("POSITION",rev=2,pwm_us=1600)
        self.p.position_us["L"] += 2
        self.step()
        self.assertFalse(self.state()["mismatch"])
        self.p.position_us["R"] += 2
        self.step()
        self.assertTrue(self.state()["stop"])
        self.step()
        self.pwm(950,1100)

    def test_browser_timeout(self):
        s = self.complete()
        self.step(80)
        r = self.web.get(BASE+ENG+"state", headers={
            "Authorization": "Bearer "+self.tokens["engineer"],
            "X-Brake-Request": s["ack"]["request_id"]})
        self.assertEqual(r.json["lease_ms"],5000)
        self.step(80)
        self.assertTrue(self.state()["active"])
        self.step(25)
        self.pwm(999,999)
        self.assertTrue(self.state()["stop"])

    def test_save_while_positioned(self):
        self.complete("POSITION", "L", pwm_us=1400)
        self.save()
        self.step(5)
        self.pwm(1400,999)
        s = self.state()
        self.assertTrue(s["active"] and s["apply_required"])
        self.assertFalse(s["stop"] or s["mismatch"])
        self.send("NUDGE", "L", rev=2, delta_us=5, status=409)
        self.complete("APPLY",rev=2)
        self.pwm(950,1100)

    def test_custom_step(self):
        self.save(R=dict(min_us=800,max_us=2100,step_us=10,apply_us=1100,release_us=1700))
        self.complete("APPLY",rev=2)
        self.complete("NUDGE",rev=2,direction=1)
        self.pwm(955,1110)
        self.send("NUDGE",rev=2,direction=0,status=400)

    def test_rc_change_before_ack(self):
        self.send()
        self.p.rc_traction_allowed = True
        self.step(3)
        self.assertTrue(self.state()["stop"])
        self.assertFalse(self.state()["ack"]["ok"])
        self.pwm(999,999)

    def test_missing_rc_and_stale(self):
        del self.c.frame["data"]["elrs"]["traction_allowed"]
        self.send(status=409)
        self.step()
        self.t += 501
        self.send(status=503)
        self.save(503)
        self.pwm(None,None)

    def test_motion_after_independent_calibration(self):
        self.save()
        self.complete("APPLY",rev=2)
        self.op("ARM")
        self.step()
        self.http("/plan",dict(name="test",type="GO_TO_DISTANCE",m=3,map_id=PROFILE["map_id"]))
        self.op("START")
        self.step(5)
        self.send(rev=2,status=409)
        self.pwm(1900,1800)
        self.assertTrue(self.http("/state")["traction_allowed"])
        self.assertFalse(self.state()["mismatch"])
        self.op("STOP")
        self.step(10)
        self.pwm(950,1100)

    def test_api_examples(self):
        import re
        doc = (ROOT/"deploy_snapshot_20261116/hmi/web_hmi/beta1/API.md").read_text(encoding="utf8")
        examples = re.findall(r"~~~jsonl?\n(.*?)\n~~~", doc, re.S)
        self.assertEqual(len(examples), 5)
        for line in examples[0].splitlines():
            req = self.http(ENG+"commands", json.loads(line), 202)
            self.step()
            ack = self.state()["ack"]
            self.assertEqual(req["id"],ack["id"])
            self.assertTrue(ack["ok"])
        for block in examples[1:]:
            json.loads(block)
        saved = self.http(ENG+"calibration",json.loads(examples[3]))
        expected = json.loads(examples[4])
        for k in "LR":
            expected[k]["timestamp"] = saved[k]["timestamp"]
        self.assertEqual(saved,expected)

    def test_reject_bad_ack(self):
        self.send("POSITION", "R", pwm_us=1320)
        post = self.o._post
        def wrong(path, frame):
            frame["pwm_r_us"] = 1390
            return post(path, frame)
        self.o._post = wrong
        self.step()
        self.o._post = post
        self.assertFalse(self.state()["ack"]["ok"])
        self.step()
        self.pwm(999,999)
        self.assertTrue(self.state()["stop"])

    def test_atomic_both_limits(self):
        self.save(R=dict(min_us=1000,max_us=1850,step_us=10,apply_us=1100,release_us=1700))
        self.complete("APPLY",rev=2)
        self.send("POSITION",rev=2,pwm_us=1900,status=400)
        self.step()
        self.pwm(950,1100)
        self.complete("POSITION",rev=2,pwm_us=1850)
        self.send("NUDGE",rev=2,delta_us=1,status=400)
        self.step()
        self.pwm(1850,1850)

    def test_log(self):
        self.save()
        self.complete("APPLY",rev=2)
        self.journal.queue.join()
        categories = {r["category"] for r in self.http("/logs/engineering")}
        self.assertTrue({"brake_calibration","brake_request","brake_ack"} <= categories)


if __name__ == "__main__":
    unittest.main()
