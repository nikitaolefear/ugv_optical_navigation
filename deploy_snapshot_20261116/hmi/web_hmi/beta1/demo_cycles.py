"""Opt-in DEMO-only round trips; the normal Controller stays unchanged."""
from .controller import Controller, Rejected, check, number

MAX_CYCLES = 20
OPEN = {"READY", "RUNNING"}


class DemoCycleController(Controller):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.cycle = None

    def cycle_active(self):
        return self.cycle is not None and self.cycle["status"] in OPEN

    def cycle_event(self, status, reason=None):
        self.cycle["status"] = status
        if reason:
            self.cycle["reason"] = reason
        self.emit("demo_cycle", "cycle", dict(self.cycle))

    def select(self, obj):
        result = super().select(obj)
        self.cycle = None
        return result

    def select_cycle(self, obj):
        check(set(obj) == {"map_id", "target_m", "repeats"})
        check(obj["map_id"] == self.profile["map_id"], "map")
        target, repeats = obj["target_m"], obj["repeats"]
        check(type(repeats) is int and 1 <= repeats <= MAX_CYCLES, "cycle_count")
        params = dict(self.defaults)
        check(number(target) and self.inside(target) and target > 2 * params["tolerance_m"], "corridor")
        check(self.safe() and self.located() and not self.stop and
              self.frame["stopped"] and self.frame["brake"] == "APPLY" and
              not self.pwm_mismatch() and abs(self.frame["position_m"]) <= params["tolerance_m"],
              "cycle_home_required", 409)
        # Ordinary Controller validates busy, service, engineering, map and limits.
        plan = super().select(dict(name="DEMO cycle", type="GO_TO_DISTANCE",
                                   map_id=obj["map_id"], m=target, params=params))
        self.cycle = dict(status="READY", target_m=target, repeats=repeats,
                          completed=0, leg="OUTBOUND", params=params)
        self.cycle_event("READY")
        return dict(plan=plan, cycle=dict(self.cycle))

    def halt(self, reason, actor="system", rejection_code=None):
        if self.cycle_active():
            self.cycle_event("STOPPED", reason)
        return super().halt(reason, actor, rejection_code)

    def command(self, action, actor):
        initial = self.cycle_active() and self.cycle["status"] == "READY" and action == "START"
        if initial:
            check(self.located() and abs(self.frame["position_m"]) <= self.cycle["params"]["tolerance_m"],
                  "cycle_home_required", 409)
        result = super().command(action, actor)
        if initial:
            self.cycle_event("RUNNING")
        elif self.cycle_active() and action in ("CANCEL", "DISARM", "SERVICE_ON"):
            self.cycle_event("CANCELLED", action)
        return result

    def confirm(self, ack):
        # Only an accepted COMPLETE acknowledgement for the current leg can
        # advance the sequence. Stale/repeated ACKs cannot start another leg.
        pending = self.pending
        advance = (self.cycle_active() and self.cycle["status"] == "RUNNING"
                   and pending and pending["action"] == "COMPLETE"
                   and ack["id"] == pending["id"])
        super().confirm(ack)
        if not advance or not self.cycle_active() or self.phase != "COMPLETE":
            return
        cycle = self.cycle
        if cycle["leg"] == "RETURN":
            cycle["completed"] += 1
            if cycle["completed"] == cycle["repeats"]:
                self.cycle_event("COMPLETE")
                return
            cycle["leg"] = "OUTBOUND"
            target = cycle["target_m"]
        else:
            cycle["leg"] = "RETURN"
            target = 0
        try:
            # All existing START gates still apply, including fresh Owner,
            # full stop, APPLY, admitted ARM, localization and engineering.
            super().select(dict(name="DEMO cycle", type="GO_TO_DISTANCE",
                                map_id=self.profile["map_id"], m=target,
                                params=dict(cycle["params"])))
            super().command("START", "demo_cycle")
        except Rejected as exc:
            self.halt("cycle_interlock", rejection_code=exc.args[0])
            return
        self.cycle_event("RUNNING")

    def state(self, engineering):
        result = super().state(engineering)
        result["cycle_supported"] = True
        result["cycle"] = None if self.cycle is None else dict(self.cycle)
        return result
