"""DEMO-only independent brake commands. All state changes use the Controller lock."""
import json
import re
import sqlite3
from contextlib import closing
from uuid import uuid4

from .controller import check, Rejected

SIDES = ("L", "R")
STEPS = (1, 5, 10, 50)
DEFAULT = dict(min_us=999, max_us=2000, apply_us=999, release_us=2000,
               step_us=1, tolerance_us=0)


def measured(frame):
    return {k: frame.get("pwm_" + k.lower() + "_us") for k in SIDES}


def endpoint(profile, action):
    return {k: profile[k][action.lower() + "_us"] for k in SIDES}


def mismatch(profile, target, actual):
    return any(actual[k] is None or abs(actual[k]-target[k]) > profile[k]["tolerance_us"]
               for k in SIDES)


class Engineering:
    def __init__(self, controller, root):
        self.c = controller
        self.path = root / "brakes.sqlite"
        self.active = False
        self.deadline = 0
        self.last = None
        self.target = None
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS profiles(revision INTEGER PRIMARY KEY, body TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS requests(key TEXT PRIMARY KEY, id TEXT)")
            row = db.execute("SELECT body FROM profiles ORDER BY revision DESC LIMIT 1").fetchone()
            if row:
                self.profile = json.loads(row[0])
            else:
                self.profile = self.version(1, dict.fromkeys(SIDES, DEFAULT), "system")
                db.execute("INSERT INTO profiles VALUES(1,?)", (json.dumps(self.profile),))
        self.previous = self.profile

    @property
    def applied(self):
        return self.profile if self.synced() else self.previous

    def connect(self):
        return sqlite3.connect(self.path, timeout=.025)

    def version(self, revision, values, actor):
        ts = self.c.clock()
        return dict(revision=revision, **{k: dict(values[k], revision=revision,
                    timestamp=ts, engineer_id=actor) for k in SIDES})

    def sources(self):
        f = self.c.frame
        data = f.get("data", {})
        return (self.c.fresh() and all(0 <= self.c.clock()-data.get(k, {}).get("ts_ms", -1000) <= 500
                for k in ("owner", "brakes", "traction", "elrs"))
                and data["owner"].get("heartbeat") is True and bool(data["owner"].get("boot_id"))
                and type(data["owner"].get("link_epoch")) is int
                and None not in measured(f).values())

    def safe(self):
        c = self.c
        f = c.frame
        return (self.sources() and c.safe() and not f["armed"] and f["stopped"]
                and f["speed_mps"] == 0 and not c.admitted and not c.service and not c.stop
                and c.run is None and c.phase not in ("RUNNING", "PAUSED", "STOPPING")
                and f["data"]["traction"].get("allowed") is False
                and f["data"]["elrs"].get("traction_allowed") is False
                and f["data"]["elrs"].get("failsafe") is False)

    def synced(self):
        return self.c.frame.get("data", {}).get("brakes", {}).get("revision") == self.profile["revision"]

    def require(self):
        check(self.sources(), "owner_unavailable", 503)
        check(self.safe() and not self.c.pending, "blocked", 409)

    def save(self, body, actor):
        self.require()
        check(body.keys() == {"expected_revision", "L", "R", "reason"}
              and type(body["expected_revision"]) is int and type(body["reason"]) is str
              and 0 < len(body["reason"].strip()) <= 200)
        old = self.profile
        check(body["expected_revision"] == old["revision"], "revision", 409)
        values = {}
        for k in SIDES:
            v = body[k]
            check(type(v) is dict and v.keys() <= DEFAULT.keys()
                  and DEFAULT.keys()-{"tolerance_us"} <= v.keys()
                  and all(type(n) is int for n in v.values()))
            lo, hi = v["min_us"], v["max_us"]
            a, r, tol = v["apply_us"], v["release_us"], v.get("tolerance_us", 0)
            check(0 < lo <= a <= hi <= 65535 and lo <= r <= hi
                  and 0 <= 2*tol < abs(a-r) and v["step_us"] in STEPS, "limits")
            values[k] = dict(v, tolerance_us=tol)
        new = self.version(old["revision"]+1, values, actor)
        try:
            with closing(self.connect()) as db, db:
                db.execute("INSERT INTO profiles VALUES(?,?)", (new["revision"], json.dumps(new)))
        except sqlite3.IntegrityError:
            raise Rejected("revision", 409)
        except sqlite3.Error:
            raise Rejected("storage", 503)
        self.previous = self.applied
        self.profile = new
        self.c.emit(actor, "brake_calibration", dict(old=old, new=new, reason=body["reason"]), True)
        return new

    def command(self, b, actor):
        c = self.c
        key, op, side = b.get("request_id"), b.get("action"), b.get("channel")
        check(type(key) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", key))
        check(side in ("BOTH", "L", "R") and op in ("APPLY", "RELEASE", "POSITION", "NUDGE"))
        fields = {"action", "channel", "revision", "request_id"}
        if op == "POSITION":
            fields.add("pwm_us")
        elif op == "NUDGE":
            fields.add("delta_us" if "delta_us" in b else "direction")
        check(b.keys() == fields and type(b["revision"]) is int)
        profile = self.profile
        closing_mode = side == "BOTH" and op == "APPLY"
        ident = uuid4().hex
        try:
            with closing(self.connect()) as db, db:
                db.execute("INSERT INTO requests VALUES(?,?)", (key, ident))
                self.require()
                if not self.active and not closing_mode:
                    check(c.frame["brake"] == "APPLY" and not c.pwm_mismatch(), "apply_required", 409)
                check(b["revision"] == profile["revision"], "revision", 409)
                check(closing_mode or self.synced(), "apply_required", 409)
                target = self.target.copy() if self.active else measured(c.frame)
                for k in SIDES if side == "BOTH" else (side,):
                    v = profile[k]
                    if op == "NUDGE":
                        if "direction" in b:
                            sign = b["direction"]
                            check(type(sign) is int and sign in (-1, 1), "step")
                            d = sign * v["step_us"]
                        else:
                            d = b["delta_us"]
                        check(type(d) is int and abs(d) in STEPS, "step")
                        target[k] += d
                    elif op == "POSITION":
                        target[k] = b["pwm_us"]
                    else:
                        target[k] = v[op.lower()+"_us"]
                    check(type(target[k]) is int and v["min_us"] <= target[k] <= v["max_us"], "limits")
        except sqlite3.IntegrityError:
            raise Rejected("duplicate_request", 409)
        except sqlite3.Error:
            raise Rejected("storage", 503)
        self.require()
        owner = c.frame["data"]["owner"]
        self.active, self.target = True, target
        self.deadline = c.clock() + 5000
        c.brake = "APPLY" if closing_mode else None
        c.pending = dict(id=ident, action="ENGINEERING", actor=actor, ts_ms=c.clock(),
                         operation=b, target_us=target, calibration=profile, exit=closing_mode,
                         boot_id=owner["boot_id"], link_epoch=owner["link_epoch"])
        c.emit(actor, "brake_request", c.pending, True)
        return self.public(c.pending)

    @staticmethod
    def public(p):
        if not p or p["action"] != "ENGINEERING":
            return None
        return dict(p["operation"], **{k: p[k] for k in
                    ("id", "ts_ms", "target_us", "ok", "reason", "confirmed_ms") if k in p})

    def record(self, ack):
        self.last = self.public(ack)
        if not ack["ok"]:
            self.last.setdefault("reason", "owner_rejected")
        self.c.emit("engineer", "brake_ack", dict(self.last, reported_us=measured(self.c.frame)), True)

    def confirm(self, ack):
        c, p = self.c, self.c.pending
        f = c.frame
        ok = (ack["ok"] and f["ts_ms"] >= p["ts_ms"] and self.safe() and self.synced()
              and f["data"]["brakes"].get("engineering") is (not p["exit"])
              and (not p["exit"] or f["brake"] == "APPLY")
              and not mismatch(self.profile, self.target, measured(f)))
        c.ack = dict(p, ok=ok, confirmed_ms=c.clock())
        self.record(c.ack)
        c.pending = None
        if not ok:
            c.halt("engineering_rejected")
        elif p["exit"]:
            self.active, self.target = False, None

    def poll(self, request_id):
        current = self.public(self.c.pending) or self.last
        if self.active and current and current["request_id"] == request_id:
            self.deadline = self.c.clock() + 5000
        return self.state()

    def state(self):
        c = self.c
        fresh = bool(self.sources())
        actual = measured(c.frame) if fresh else dict.fromkeys(SIDES)
        target = self.target
        reference = self.profile if c.pending or c.stop else self.applied
        if target is None and c.brake in ("APPLY", "RELEASE"):
            target = endpoint(reference, c.brake)
        channels = {}
        for k in SIDES:
            want = target and target[k]
            channels[k] = dict(target_us=want, reported_us=actual[k], mechanical_state="UNKNOWN",
                mismatch=None if not fresh or want is None else
                abs(want-actual[k]) > reference[k]["tolerance_us"])
        return dict(transport=c.transport, active=self.active, fresh=fresh, ts_ms=c.frame.get("ts_ms"),
                    lease_ms=max(0, self.deadline-c.clock()) if self.active else 0,
                    boot_id=c.frame.get("data", {}).get("owner", {}).get("boot_id"),
                    revision=self.profile["revision"],
                    apply_required=(not self.synced() or (not self.active and (
                        c.frame.get("brake") != "APPLY" or c.pwm_mismatch()))),
                    available=bool(self.safe() and not c.pending), stop=c.stop,
                    mismatch=mismatch(reference, target, actual) if fresh and target else None,
                    pending=self.public(c.pending), ack=self.last, **channels)
