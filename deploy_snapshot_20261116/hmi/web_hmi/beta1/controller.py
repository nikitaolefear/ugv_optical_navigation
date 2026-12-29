"""Local Beta Owner port. No imports of hardware drivers."""
import math
import time
from uuid import uuid4

from .telemetry_status import attach_status, bms_view, deployment_view


def now():
    return time.time_ns() // 1_000_000


def check(condition, code="invalid", status=400):
    if not condition:
        raise Rejected(code, status)


class Rejected(Exception):
    pass


def number(x):
    return type(x) in (float, int) and abs(x) < 1e100


KEYS = {"forward_mps", "reverse_mps", "accel_mps2", "decel_mps2", "tolerance_m"}
ACTIVE = {"RUNNING", "PAUSED", "STOPPING"}
FLAGS = "armed stopped safe localized oriented inhibit watchdog_ok estop".split()


class Controller:
    def __init__(self, profile, emit, clock=now, transport="DEMO"):
        self.profile, self.emit, self.clock = profile, emit, clock
        self.transport = transport
        self.lo, self.hi = profile["min_m"], profile["max_m"]
        check(number(self.lo) and number(self.hi) and self.lo <= 0 <= self.hi)
        self.markers = {}
        for row in profile["markers"]:
            i, m = row["id"], row["m"]
            check(type(i) is int and i not in self.markers and self.inside(m))
            self.markers[i] = m
        check(self.markers and type(profile["map_id"]) is str and profile["map_id"])
        self.defaults = self.params(profile["defaults"])
        self.phase = "IDLE"
        self.service = self.stop = self.admitted = False
        self.pending = self.ack = self.mission = self.service_since = None
        self.frame = {}
        self.velocity = 0
        self.brake = "APPLY"
        self.run = None
        self.eng = None
        self.stop_diagnostic = self.last_stop_diagnostic = None

    def inside(self, x):
        return number(x) and self.lo <= x <= self.hi

    def params(self, obj):
        check(type(obj) is dict and obj.keys() == KEYS)
        for key, value in obj.items():
            lo, hi = self.profile["limits"][key]
            check(number(value) and 0 < lo <= value <= hi, "limits")
        return obj

    def validate(self, obj):
        check(obj.get("map_id") == self.profile["map_id"], "map")
        name = obj.get("name")
        check(type(name) is str and name.strip() and len(name) <= 160)
        kind = obj.get("type")
        check(kind in ("GO_TO_DISTANCE", "GO_TO_MARKER", "RETURN_HOME"))
        fields = {"name", "map_id", "params", "favorite", "type", "id"}
        if kind == "GO_TO_MARKER":
            fields.add("marker_id")
            check(type(obj.get("marker_id")) is int and obj["marker_id"] in self.markers)
        elif kind == "GO_TO_DISTANCE":
            fields.add("m")
            check(self.inside(obj.get("m")), "corridor")
        check(obj.keys() <= fields and type(obj.get("favorite", False)) is bool)
        return dict(obj, params=self.params(obj.get("params", self.defaults)),
                    favorite=obj.get("favorite", False))

    def age(self):
        return self.clock() - self.frame["ts_ms"] if self.frame else None

    def fresh(self):
        age = self.age()
        return age is not None and 0 <= age <= 500

    def pwm_mismatch(self):
        left, right = self.frame.get("pwm_l_us"), self.frame.get("pwm_r_us")
        if (self.eng and "revision" in self.frame.get("data", {}).get("brakes", {})
                and self.frame.get("brake") in ("APPLY", "RELEASE")):
            from .engineering import endpoint, measured, mismatch
            return mismatch(self.eng.applied, endpoint(self.eng.applied, self.frame["brake"]),
                            measured(self.frame))
        return left is not None and right is not None and left != right

    def located(self):
        f = self.frame
        return self.fresh() and f["localized"] and f["oriented"] and self.inside(f["position_m"])

    def safe(self):
        f = self.frame
        return (self.fresh() and f["safe"] and f["watchdog_ok"]
                and not f["inhibit"] and not f["estop"])

    def plan(self):
        if not self.mission:
            return None
        obj = self.mission
        target = self.markers.get(obj.get("marker_id"), obj.get("m", 0))
        nearest = min(self.markers, key=lambda i: abs(target - self.markers[i]))
        distance = direction = None
        if self.located():
            delta = target - self.frame["position_m"]
            distance = abs(delta)
            direction = "FORWARD" if delta > 0 else "BACKWARD" if delta < 0 else "HERE"
        return dict(mission=obj, target_m=target, nearest_id=nearest,
                    offset_m=target-self.markers[nearest], distance_m=distance, direction=direction)

    def select(self, obj):
        check(not self.eng or not self.eng.active, "engineering", 409)
        check(self.phase not in ACTIVE and not self.pending and not self.service, "busy", 409)
        self.mission = self.validate(obj)
        self.phase = "READY"
        return self.plan()

    def issue(self, action, actor):
        check(self.transport != "LIVE_READONLY", "readonly", 409)
        self.pending = dict(id=uuid4().hex, action=action, actor=actor, ts_ms=self.clock())
        if action in ("SERVICE_ON", "RELEASE"):
            self.pending["brake"] = "RELEASE"
        if action in ("START", "RESUME"):
            self.pending["plan"] = self.plan()
        else:
            self.velocity = 0
        if action in ("STOP", "DISARM", "SERVICE_OFF", "APPLY", "CANCEL", "COMPLETE", "PAUSE", "RESET"):
            self.brake = "APPLY"
        self.emit(actor, "command", self.pending)
        return self.pending

    def finish(self, result):
        if self.run:
            self.emit(self.run["actor"], "mission", dict(self.run, result=result,
                      duration_ms=self.clock()-self.run["start_ms"]))
            self.run = None

    def stop_snapshot(self, reason, actor, rejection_code=None):
        """Fixed, read-only diagnostic fields from before the STOP mutation."""
        f, p, a = self.frame, self.pending, self.ack
        cycle = getattr(self, "cycle", None)
        snapshot = dict(reason=reason, actor=actor, ts_ms=self.clock(),
                        phase=self.phase, fresh=self.fresh(), age_ms=self.age(),
                        admitted=self.admitted, service=self.service,
                        pending_action=p["action"] if p else None,
                        pending_age_ms=self.clock()-p["ts_ms"] if p else None,
                        last_ack_action=a.get("action") if a else None,
                        last_ack_ok=a.get("ok") if a else None,
                        brake_requested=self.brake, brake_reported=f.get("brake"),
                        **{k: f.get(k) for k in FLAGS + ["position_m", "speed_mps",
                                                         "pwm_l_us", "pwm_r_us"]})
        data = f.get("data", {})
        local_stop = data.get("safety", {}).get("stop")
        snapshot["owner_stop"] = local_stop if type(local_stop) is bool else None
        for source in ("vesc_c", "vesc_d"):
            fault = data.get(source, {}).get("fault")
            snapshot[source + "_fault"] = fault if number(fault) or type(fault) is bool else None
        if rejection_code is not None:
            snapshot["rejection_code"] = rejection_code
        if cycle:
            snapshot["cycle"] = {k: cycle[k] for k in ("completed", "repeats", "leg")}
        return snapshot

    def halt(self, reason, actor="system", rejection_code=None):
        if self.transport == "LIVE_READONLY":
            # Observer incidents must never enter the Owner command channel.
            self.last_stop_diagnostic = self.stop_snapshot(reason, actor, rejection_code)
            return None
        diagnostic = None
        if not self.stop or self.stop_diagnostic is None:
            diagnostic = self.stop_diagnostic = self.stop_snapshot(reason, actor, rejection_code)
            if reason != "restart":
                self.last_stop_diagnostic = diagnostic
        if self.pending:
            self.ack = dict(self.pending, ok=False, reason=reason, confirmed_ms=self.clock())
            if self.pending["action"] == "ENGINEERING":
                self.eng.record(self.ack)
            else:
                self.emit(self.pending["actor"], "ack", self.ack)
        if self.eng:
            self.eng.active, self.eng.target = False, None
        self.stop = True
        self.admitted = False
        self.phase = "STOPPED"
        self.velocity = 0
        self.brake = "APPLY"
        self.finish(reason)
        details = dict(reason=reason, superseded=self.pending and self.pending["id"])
        if diagnostic is not None:
            details["diagnostic"] = diagnostic
        self.emit(actor, "stop", details)
        return self.issue("STOP", actor)

    def command(self, action, actor):
        if self.transport == "LIVE_READONLY":
            check(False, "readonly", 409)
        if action == "STOP":
            return self.halt("STOP", actor)
        if self.eng:
            check(not self.eng.active, "engineering", 409)
            if action in ("ARM", "SERVICE_ON", "START", "RESUME") and self.eng.profile["revision"] > 1:
                check(self.eng.synced() and not self.pwm_mismatch(), "apply_required", 409)
        f = self.frame
        stopped = self.fresh() and f["stopped"]
        idle = self.phase not in ACTIVE
        allowed = {
            "ARM": idle and not self.service and stopped and self.safe() and not f["armed"],
            "DISARM": True,
            "RESET": self.transport == "DEMO" and self.stop and idle and stopped
                     and f["brake"] == "APPLY" and self.safe() and not f["armed"]
                     and not self.service and not f["estop"],
            "SERVICE_ON": idle and stopped and f["brake"] == "APPLY" and self.safe() and not f["armed"]
                          and not self.service and not self.stop,
            "SERVICE_OFF": self.service,
            "APPLY": self.service,
            "RELEASE": self.service and self.safe() and f["brake"] in ("APPLY", "RELEASE") and not self.stop and not f["armed"],
            "CANCEL": self.phase in ACTIVE | {"READY"},
            "PAUSE": self.phase == "RUNNING",
            "START": self.phase == "READY",
            "RESUME": self.phase == "PAUSED",
        }
        check(type(action) is str and action in allowed, "action")
        if self.pending or not allowed[action]:
            if self.stop and action in ("SERVICE_ON", "RELEASE", "START", "RESUME"):
                check(False, "stop_latched", 409)
            if action == "RESET":
                check(False, "reset_blocked", 409)
            check(False, "blocked", 409)
        if action in ("START", "RESUME"):
            check(stopped and self.admitted and self.safe() and self.located()
                  and f["armed"] and f["brake"] == "APPLY" and not self.pwm_mismatch()
                  and not self.stop and not self.service, "no_permit", 409)
        if action == "DISARM":
            self.admitted = False
        return self.issue(action, actor)

    def confirm(self, ack):
        p, f = self.pending, self.frame
        if not p or ack["id"] != p["id"]:
            self.emit("owner", "ignored_ack", ack, True)
            return
        a = p["action"]
        if a == "ENGINEERING":
            return self.eng.confirm(ack)
        ok = ack["ok"] and f["ts_ms"] >= p["ts_ms"]
        if a == "ARM":
            ok &= f["brake"] == "APPLY"
        if a in ("ARM", "START", "RESUME"):
            ok &= f["armed"] and self.safe() and f["stopped"]
        if a in ("START", "RESUME"):
            ok &= self.located() and self.admitted and not self.stop and f["brake"] == "RELEASE"
        if a in ("SERVICE_ON", "RELEASE"):
            ok &= self.safe() and not f["armed"] and not self.stop and f["brake"] == "RELEASE"
        if a == "SERVICE_ON":
            ok &= f["stopped"]
        if a in ("STOP", "DISARM", "CANCEL", "PAUSE", "COMPLETE", "SERVICE_OFF", "APPLY"):
            ok &= f["brake"] == "APPLY"
        if a in ("STOP", "DISARM", "CANCEL", "PAUSE", "COMPLETE", "RESET"):
            ok &= f["stopped"]
        if a in ("DISARM", "RESET"):
            ok &= not f["armed"]
        if a == "RESET":
            ok &= f["brake"] == "APPLY" and self.safe() and not self.service
        self.ack = dict(p, ok=ok, confirmed_ms=self.clock())
        self.emit(p["actor"], "ack", self.ack)
        self.pending = None
        if not ok:
            self.halt("owner_rejected")
            return
        if a == "ARM":
            self.stop, self.admitted = False, True
            self.stop_diagnostic = None
        elif a == "RESET":
            self.stop = False
            self.admitted = False
            self.phase = "IDLE"
            self.brake = "APPLY"
            self.stop_diagnostic = None
            self.emit(p["actor"], "reset", dict(armed=False, brake="APPLY", admitted=False))
        elif a in ("START", "RESUME"):
            plan = self.plan()
            if a == "START":
                self.run = dict(id=p["id"], actor=p["actor"], start_ms=self.clock(),
                                start_m=f["position_m"], plan=plan, distance_m=0, peak_mps=0)
            self.phase = "RUNNING"
            self.direction = plan["direction"]
            self.brake = "RELEASE"
        elif a == "PAUSE":
            self.phase = "PAUSED"
        elif a in ("DISARM", "COMPLETE", "CANCEL"):
            if a == "COMPLETE" and (not self.located() or self.plan()["distance_m"] >
                                    self.mission["params"]["tolerance_m"]):
                self.halt("outside_tolerance")
                return
            self.finish(a)
            self.phase = "CANCELLED" if a == "CANCEL" else ("IDLE" if a == "DISARM" else a)
        elif a.startswith("SERVICE_"):
            self.service = a == "SERVICE_ON"
            self.brake = f["brake"]
            duration = 0 if self.service else self.clock()-self.service_since
            self.service_since = self.clock() if self.service else None
            self.emit(p["actor"], "service", dict(enabled=self.service, duration_ms=duration))
        elif a in ("APPLY", "RELEASE"):
            self.brake = a

    def guard(self):
        if self.transport == "LIVE_READONLY":
            return
        action = self.pending and self.pending["action"]
        if action == "STOP":
            return
        if self.eng and self.eng.active:
            if self.clock() >= self.eng.deadline:
                self.halt("engineering_client_timeout")
                return
            if not self.eng.safe() or (not action and (
                    self.frame["data"]["brakes"].get("revision") != self.eng.applied["revision"]
                    or self.eng.state()["mismatch"]
                    or self.frame["data"]["brakes"].get("engineering") is not True)):
                self.halt("engineering_interlock")
                return
        if self.fresh() and self.frame["estop"] and not self.stop:
            self.halt("estop")
            return
        # A missing frame is not an emergency in confirmed manual transport.
        # Never replay an unconfirmed release after a gap.
        if self.service and not self.stop and not self.fresh() and action in (None, "RELEASE"):
            if action:
                self.ack = dict(self.pending, ok=False, reason="link_loss", confirmed_ms=self.clock())
                self.emit(self.pending["actor"], "ack", self.ack)
                self.pending = None
            self.velocity = 0
            return
        if (action == "RELEASE" and self.service and self.frame["brake"] == "APPLY"
                and self.clock()-self.pending["ts_ms"] > 2000):
            self.ack = dict(self.pending, ok=False, reason="timeout", confirmed_ms=self.clock())
            self.emit(self.pending["actor"], "ack", self.ack)
            self.pending = None
            self.brake = "APPLY"
        elif action and self.clock()-self.pending["ts_ms"] > 2000:
            self.halt("timeout")
        elif self.service and not self.stop and self.fresh() and (
                not self.safe() or self.frame["armed"] or self.frame["brake"] is None
                or (not action and self.frame["brake"] != self.brake)):
            self.halt("service_interlock")
        elif self.admitted and (not self.safe() or not self.frame["armed"]):
            self.halt("lost_permit")
        elif (self.phase in ACTIVE or action in ("START", "RESUME")) and not self.located():
            self.halt("lost_position")
        elif self.phase == "RUNNING" and not action and (
                self.frame["brake"] != "RELEASE" or self.pwm_mismatch()):
            self.halt("brake_interlock")
        elif action in ("ARM", "SERVICE_ON", "RELEASE") and not self.safe():
            self.halt("unsafe")

    def receive(self, f):
        self.guard()
        check(f.get("transport") == self.transport, "transport", 409)
        ts = f.get("ts_ms")
        check(type(ts) is int and self.frame.get("ts_ms", 0) < ts
              and 0 <= self.clock()-ts <= 500, "stale", 409)
        check(all(type(f.get(k)) is bool for k in FLAGS))
        speed = f.get("speed_mps")
        check((number(speed) and (not f["stopped"] or speed == 0))
              or (self.transport == "LIVE_READONLY" and "speed_mps" in f
                  and speed is None and not f["stopped"]))
        check("position_m" in f and (f["position_m"] is None or number(f["position_m"])))
        check(f.get("brake") in ("APPLY", "RELEASE", None))
        check(all(f.get(k) is None or type(f[k]) is int for k in ("pwm_l_us", "pwm_r_us")))
        check(type(f.get("data")) is dict and all(type(v) is dict and
              type(v.get("ts_ms")) is int and 0 <= v["ts_ms"] <= ts for v in f["data"].values()))
        ack = f.get("ack")
        if ack is not None:
            check(type(ack) is dict and type(ack.get("id")) is str and type(ack.get("ok")) is bool)
        prev, self.frame = self.frame, f
        owner = f["data"].get("owner", {})
        old_boot = prev.get("data", {}).get("owner", {}).get("boot_id")
        local_stop = f["data"].get("safety", {}).get("stop")
        if old_boot and old_boot != owner.get("boot_id"):
            self.service = False
            self.service_since = None
            self.halt("owner_restart")
        elif local_stop and (not self.stop if self.transport != "LIVE_READONLY"
                             else prev.get("data", {}).get("safety", {}).get("stop") is not True):
            self.halt("owner_stop")
        keys = ("estop", "watchdog_ok", "inhibit", "safe", "localized", "oriented")
        if any(prev.get(k) != f[k] for k in keys):
            self.emit("owner", "safety", {k:f[k] for k in keys})
        for source in ("vesc_c", "vesc_d", "pixhawk", "elrs", "externalnav", "pi", "owner"):
            for key in ("fault", "failsafe", "healthy"):
                value = f["data"].get(source, {}).get(key)
                if value != prev.get("data", {}).get(source, {}).get(key):
                    self.emit("owner", "fault", dict(source=source, field=key, value=value))
        self.guard()
        if self.run and self.located():
            self.run["distance_m"] += abs(f["position_m"]-prev["position_m"])
            if speed is not None:
                self.run["peak_mps"] = max(self.run["peak_mps"], abs(speed))
        if ack and self.transport != "LIVE_READONLY":
            self.confirm(ack)
        self.guard()
        if self.phase == "RUNNING" and not self.pending:
            plan, params = self.plan(), self.mission["params"]
            remaining = plan["distance_m"] - params["tolerance_m"]
            if remaining <= 0:
                self.phase = "STOPPING"
                self.issue("COMPLETE", "controller")
            elif self.direction != plan["direction"]:
                self.halt("overshoot")
            else:
                forward = self.direction == "FORWARD"
                dt = (ts-prev["ts_ms"])/1000
                speed = min(params["forward_mps" if forward else "reverse_mps"],
                            abs(self.velocity)+params["accel_mps2"]*dt,
                            math.sqrt(2*params["decel_mps2"]*remaining))
                self.velocity = speed if forward else -speed
        self.emit("owner", "frame", dict(frame=f, age_ms=self.age(), plan=self.plan(), phase=self.phase, service=self.service,
                  stop=self.stop, request=self.request(), mission_id=self.run and self.run["id"]), True)

    def request(self):
        if self.transport == "LIVE_READONLY":
            return dict(pending=None, service=False, stop=None, brake=None,
                        traction_allowed=False, velocity_mps=None)
        allowed = (self.phase == "RUNNING" and not self.pending and self.admitted
                   and self.safe() and self.located() and not self.service and not self.stop)
        return dict(pending=self.pending, service=self.service, stop=self.stop,
                    brake=self.brake, traction_allowed=allowed,
                    velocity_mps=self.velocity if allowed else 0)

    def state(self, engineering):
        f = self.frame
        fresh = self.fresh()
        left, right = f.get("pwm_l_us"), f.get("pwm_r_us")
        pwm = None
        if fresh and None not in (left, right):
            if self.eng and self.eng.active:
                pwm = "MISMATCH" if self.eng.state()["mismatch"] else None
            elif self.pwm_mismatch():
                pwm = "MISMATCH"
            elif left == right:
                pwm = left
        data = {}
        for key, value in f.get("data", {}).items():
            if engineering or key not in ("brakes", "owner"):
                age = self.clock()-value["ts_ms"]
                data[key] = dict(value, age_ms=age, fresh=0 <= age <= 500)
        data, power = attach_status(data, fresh)
        if self.transport == "LIVE_READONLY":
            data["bms"] = bms_view(data.get("bms"), fresh)
        telemetry = dict(data=data, power=power,
                         **{k: f.get(k) for k in FLAGS + ["speed_mps", "position_m", "ts_ms"]})
        result = dict(self.request(), transport=self.transport, phase=self.phase, fresh=fresh,
                    age_ms=self.age(), armed=f["armed"] if fresh else None,
                    pwm_us=pwm, telemetry=telemetry, plan=self.plan(), ack=self.ack,
                    profile=self.profile, defaults=self.defaults,
                    confirmed_brake=f.get("brake") if fresh else None)
        if self.transport == "LIVE_READONLY":
            physical_stop = None
            if fresh:
                safety = f.get("data", {}).get("safety") if isinstance(f.get("data"), dict) else None
                if (isinstance(safety, dict) and type(safety.get("stop")) is bool
                        and 0 <= self.clock() - safety["ts_ms"] <= 500):
                    physical_stop = safety["stop"]
            result["stop"] = physical_stop
            result["stop_source"] = "physical_owner"
        result["engineering_active"] = bool(self.eng and self.eng.active)
        result["stop_diagnostic"] = self.stop_diagnostic
        result["last_stop_diagnostic"] = self.last_stop_diagnostic
        if self.transport == "LIVE_READONLY":
            result["phase"] = "STOPPED" if physical_stop is True else "OBSERVING"
            result["brake"] = result["confirmed_brake"]
            result["velocity_mps"] = f.get("speed_mps") if fresh else None
            result["stop_diagnostic"] = (self.stop_snapshot("owner_stop", "physical_owner")
                                         if physical_stop is True else None)
        result["power"] = power
        result["deployment"] = deployment_view(self.transport)
        for key in ("ack", "pending"):
            if result[key]:
                result[key] = {k:v for k,v in result[key].items()
                               if k not in ("calibration", "target_us", "operation")}
        return result
