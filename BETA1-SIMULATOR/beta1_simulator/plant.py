"""1-D DEMO rover plant.

Follows Backend Owner request (velocity, brake, pending actions). Does not plan
missions. Reuses DAY34 rules: STOP latch, reverse only after full stop, no
automatic resume. Never opens serial, CAN, or MAVLink.
"""
from __future__ import annotations

import math
from uuid import uuid4
import time
from typing import Any

from . import APPLY_PWM, GUIDED_MODE, HOLD_MODE, RELEASE_PWM, TRANSPORT

STOP_SNAP_MPS = 1e-4
EMERGENCY_DECEL = 1.0


def now_ms() -> int:
    return time.time_ns() // 1_000_000


class Plant:
    def __init__(self, profile: dict, clock=now_ms):
        self.boot_id = uuid4().hex
        self.link_epoch = 0
        self.engineering = False
        self.rc_traction_allowed = False
        self.revision = 1
        self.endpoints = {"APPLY": dict.fromkeys("LR", APPLY_PWM),
                          "RELEASE": dict.fromkeys("LR", RELEASE_PWM)}
        self.position_us = None
        self.profile = profile
        self.clock = clock
        self.min_m = float(profile["min_m"])
        self.max_m = float(profile["max_m"])
        defaults = profile["defaults"]
        self.accel = float(defaults["accel_mps2"])
        self.decel = float(defaults["decel_mps2"])
        self.position_m = 0.0
        self.speed_mps = 0.0
        self.target_m = 0.0
        self.accel_now = 0.0
        self.armed = False
        self.service = False
        self.stop_latched = False
        self.hold = True
        self.brake = self.confirmed_brake = "APPLY"
        self.inhibit = False
        self.watchdog_ok = True
        self.estop = False
        self.localized = True
        self.oriented = True
        self.last_request_ms = self.clock()
        self.executed_ids: set[str] = set()
        self.pending_ack: dict | None = None
        self.last_action = None
        self._command_velocity = 0.0
        self.faults = {
            "link_loss": False,
            "lost_position": False,
            "vesc_fault": False,
            "stale_telemetry": False,
            "stop": False,
        }
        self.battery_soc = 86.0
        self._last_tick_ms = self.clock()

    def set_fault(self, name: str, enabled: bool) -> None:
        if name not in self.faults:
            raise ValueError(name)
        self.faults[name] = bool(enabled)
        if name == "lost_position":
            self.localized = not enabled
        if name == "vesc_fault":
            if enabled:
                self.speed_mps = 0.0
                self.brake = "APPLY"
        if name == "stop" and enabled:
            self._latch_stop()

    def clear_faults(self) -> None:
        for key in list(self.faults):
            self.faults[key] = False
        self.localized = True

    def note_link(self, alive: bool) -> None:
        if alive:
            self.last_request_ms = self.clock()
            self.watchdog_ok = True
        else:
            self.watchdog_ok = False
            self._coast_stop()

    def remaining_m(self) -> float:
        return abs(self.target_m - self.position_m)

    def stopped(self) -> bool:
        return abs(self.speed_mps) <= STOP_SNAP_MPS

    def snapshot_motion(self) -> dict[str, Any]:
        return {
            "position_m": None if not self.localized else round(self.position_m, 4),
            "target_m": self.target_m,
            "speed_mps": 0.0 if self.stopped() else round(self.speed_mps, 4),
            "accel_mps2": round(self.accel_now, 4),
            "decel_mps2": self.decel,
            "remaining_m": None if not self.localized else round(self.remaining_m(), 4),
            "armed": self.armed,
            "hold": self.hold,
            "service": self.service,
            "brake": self.brake,
            "stop": self.stop_latched,
            "stopped": self.stopped(),
            "faults": dict(self.faults),
            "transport": TRANSPORT,
            "demo": True,
        }

    def apply_request(self, request: dict | None) -> None:
        if not request:
            self.note_link(False)
            return
        if self.clock() - self.last_request_ms > 300:
            self.note_link(False)
        self.note_link(True)
        # Only acknowledged transitions can enter service or release a brake.
        # A fresh Owner must never adopt RELEASE from a stale level request.
        pending = request.get("pending") or {}
        pending_action = pending.get("action") if isinstance(pending, dict) else None
        # RESET is the confirmed DEMO clear of the STOP latch. Backend keeps
        # request.stop True until that ACK, so the level request must not
        # immediately re-latch and undo RESET. A later STOP still latches.
        reset_hold = pending_action == "RESET" or (
            self.last_action == "RESET" and bool(request.get("stop")) and not pending_action
        )
        if not request.get("service") and not request.get("pending"):
            self.service = False
        if request.get("stop") and not reset_hold:
            self._latch_stop()
        brake = request.get("brake")
        if brake == "APPLY" and not self.engineering and not self._busy_pending():
            self.brake = "APPLY"
        plan = None
        if isinstance(pending, dict):
            plan = pending.get("plan")
        if isinstance(plan, dict) and plan.get("target_m") is not None:
            self.target_m = float(plan["target_m"])
        if pending and pending.get("id") and pending["id"] not in self.executed_ids:
            self._execute(pending, request)
        velocity = float(request.get("velocity_mps") or 0.0)
        traction = bool(request.get("traction_allowed"))
        self._command_velocity = velocity if traction and not self.engineering else 0.0

    def tick(self, dt: float | None = None) -> None:
        now = self.clock()
        if dt is None:
            dt = max(0.0, (now - self._last_tick_ms) / 1000.0)
        self._last_tick_ms = now
        if dt > 0.25:
            dt = 0.25
        if self.clock() - self.last_request_ms > 300:
            self.watchdog_ok = False
            self._coast_stop()
        if self.engineering and (self.armed or self.service or not self.stopped()
                                or self.rc_traction_allowed):
            self._latch_stop()
        if (self.estop or self.inhibit or self.faults["vesc_fault"]
                or (not self.hold and (not self.localized or not self.oriented))):
            self._latch_stop()
        cmd = 0.0 if self._traction_blocked() else getattr(self, "_command_velocity", 0.0)
        self._integrate(cmd, dt)
        if self.pending_ack and self.pending_ack.get("ok") is None and self._action_complete(
            self.pending_ack["action"]
        ):
            self.pending_ack["ok"] = True

    def consume_ack(self) -> dict | None:
        ack = self.pending_ack
        if ack and ack.get("ok") is True:
            self.pending_ack = None
            return {"id": ack["id"], "ok": True}
        if ack and ack.get("ok") is False:
            self.pending_ack = None
            return {"id": ack["id"], "ok": False}
        return None

    def frame_flags(self) -> dict[str, Any]:
        pwm = self.position_us if self.engineering else self.endpoints.get(self.brake, {})
        vesc_ok = not self.faults["vesc_fault"]
        safe = (
            vesc_ok
            and self.watchdog_ok
            and not self.inhibit
            and not self.estop
            and not self.faults["link_loss"]
        )
        speed = 0.0 if self.stopped() else float(self.speed_mps)
        return {
            "transport": TRANSPORT,
            "armed": self.armed,
            "stopped": self.stopped() and speed == 0.0,
            "safe": safe,
            "localized": self.localized and not self.faults["lost_position"],
            "oriented": self.oriented,
            "position_m": None if (not self.localized or self.faults["lost_position"]) else self.position_m,
            "speed_mps": speed if not self.stopped() else 0.0,
            "inhibit": self.inhibit,
            "watchdog_ok": self.watchdog_ok,
            "estop": self.estop,
            "brake": self.brake,
            "pwm_l_us": pwm.get("L"),
            "pwm_r_us": pwm.get("R"),
        }

    def pixhawk_mode(self) -> int:
        if self.armed and not self.hold and not self.stop_latched:
            return GUIDED_MODE
        return HOLD_MODE

    def _busy_pending(self) -> bool:
        return bool(self.pending_ack and self.pending_ack.get("ok") is None)

    def _latch_stop(self) -> None:
        self.engineering = False
        self.position_us = None
        self.stop_latched = True
        self.hold = True
        self.brake = "APPLY"
        self._command_velocity = 0.0

    def _coast_stop(self) -> None:
        self.link_epoch += 1
        if self.engineering:
            self._latch_stop()
        self._command_velocity = 0.0
        if not self.service:
            if not self.hold or not self.stopped():
                self._latch_stop()
            self.brake = "APPLY"
        elif (self.stop_latched or self.estop or self.inhibit or self.faults["vesc_fault"]
              or self.brake not in ("APPLY", "RELEASE")):
            self._latch_stop()

    def _traction_blocked(self) -> bool:
        return (
            self.stop_latched
            or self.engineering
            or self.service
            or not self.armed
            or self.brake != "RELEASE"
            or self.hold
            or self.faults["vesc_fault"]
            or self.faults["link_loss"]
            or not self.watchdog_ok
            or self.estop
            or self.inhibit
        )

    def _profile(self, profile):
        # Only the synthetic Plant consumes these values.
        if not isinstance(profile, dict) or type(profile.get("revision")) is not int:
            return False
        if profile["revision"] < self.revision:
            return False
        for k in "LR":
            v = profile.get(k)
            if not isinstance(v, dict) or not all(type(v.get(n)) is int for n in
                    ("min_us", "max_us", "apply_us", "release_us")):
                return False
            if not all(0 < v["min_us"] <= v[n] <= v["max_us"] <= 65535
                       for n in ("apply_us", "release_us")) or v["apply_us"] == v["release_us"]:
                return False
        self.endpoints = {op: {k: profile[k][op.lower()+"_us"] for k in "LR"}
                          for op in ("APPLY", "RELEASE")}
        self.revision = profile["revision"]
        return True

    def _position(self, pending, request):
        profile, target = pending.get("calibration"), pending.get("target_us")
        if (self.service or self.armed or not self.stopped() or not self.hold
                or self.stop_latched or not self.frame_flags()["safe"] or self.rc_traction_allowed
                or request.get("traction_allowed") is not False or request.get("service")
                or pending.get("boot_id") != self.boot_id or pending.get("link_epoch") != self.link_epoch
                or not isinstance(target, dict) or not isinstance(profile, dict)
                or (not pending.get("exit") and profile.get("revision") != self.revision)
                or not self._profile(profile)):
            return False
        if not all(type(target.get(k)) is int and profile[k]["min_us"] <= target[k]
                   <= profile[k]["max_us"] for k in "LR"):
            return False
        if pending.get("exit") and target != self.endpoints["APPLY"]:
            return False
        self.engineering = not pending["exit"]
        self.position_us = target.copy() if self.engineering else None
        self.brake = None if self.engineering else "APPLY"
        return True

    def _execute(self, pending: dict, request: dict) -> None:
        action = pending.get("action")
        ident = pending["id"]
        self.executed_ids.add(ident)
        self.last_action = action
        self.pending_ack = {"id": ident, "action": action, "ok": None}
        if action == "STOP":
            self._latch_stop()
            if "calibration" in pending:
                self.pending_ack["ok"] = None if self._profile(pending["calibration"]) else False
        elif action == "ENGINEERING":
            if not self._position(pending, request):
                self._latch_stop()
                self.pending_ack["ok"] = False
        elif self.engineering:
            self._latch_stop()
            self.pending_ack["ok"] = False
        elif action == "ARM":
            if (self.stopped() and not self.armed and not self.service and self.brake == "APPLY"
                    and self.frame_flags()["safe"] and not self.faults["stop"]):
                self.armed = True
                self.stop_latched = False
                # Explicit ARM after DISARM clears the command latch.
                self.hold = True
            else:
                self.pending_ack["ok"] = False
        elif action == "RESET":
            if (self.stopped() and not self.armed and not self.service and self.brake == "APPLY"
                    and self.frame_flags()["safe"] and not self.faults["stop"]):
                self.stop_latched = False
                self.hold = True
                self.brake = "APPLY"
                self.armed = False
            else:
                self.pending_ack["ok"] = False
        elif action == "DISARM":
            self.armed = False
            self.hold = True
            self.brake = "APPLY"
            self._command_velocity = 0.0
        elif action == "SERVICE_ON":
            if (not self.armed and self.stopped() and not self.stop_latched
                    and self.frame_flags()["safe"]):
                self.service = True
                self.brake = "RELEASE"
                self.hold = True
            else:
                self.pending_ack["ok"] = False
        elif action == "SERVICE_OFF":
            self.service = False
            self.brake = "APPLY"
        elif action == "APPLY":
            self.brake = "APPLY"
        elif action == "RELEASE":
            if self.service and not self.armed and not self.stop_latched and self.frame_flags()["safe"]:
                self.brake = "RELEASE"
            else:
                self.pending_ack["ok"] = False
        elif action in ("START", "RESUME"):
            if (
                self.armed
                and self.stopped()
                and not self.service
                and not self.stop_latched
                and self.localized and self.oriented and self.frame_flags()["safe"]
                and not request.get("stop")
            ):
                self.hold = False
                self.brake = "RELEASE"
            else:
                self.pending_ack["ok"] = False
        elif action in ("PAUSE", "CANCEL", "COMPLETE"):
            self.hold = True
            self.brake = "APPLY"
            self._command_velocity = 0.0
        else:
            self.pending_ack["ok"] = False

    def _action_complete(self, action: str) -> bool:
        if action in ("STOP", "DISARM", "PAUSE", "CANCEL", "COMPLETE", "SERVICE_OFF", "APPLY"):
            return self.stopped() and self.brake == "APPLY"
        if action == "RESET":
            return self.stopped() and not self.armed and self.brake == "APPLY" and not self.stop_latched
        if action in ("SERVICE_ON", "RELEASE"):
            return (not self.armed) and self.brake == "RELEASE" and (action == "RELEASE" or self.stopped())
        if action == "ARM":
            return self.armed and self.stopped()
        if action in ("START", "RESUME"):
            return self.armed and self.stopped()
        return True

    def _integrate(self, command: float, dt: float) -> None:
        if dt <= 0:
            self.accel_now = 0.0
            if self.stopped():
                self.speed_mps = 0.0
            return
        # Reverse is allowed only after a full stop.
        if (not self.stopped()) and command != 0.0 and (self.speed_mps * command) < 0:
            command = 0.0
        if self.stop_latched or self.faults["vesc_fault"]:
            command = 0.0
        limit = EMERGENCY_DECEL if (command == 0.0 or self.hold or self.stop_latched) else (
            self.accel if abs(command) > abs(self.speed_mps) else self.decel
        )
        prev = self.speed_mps
        delta = command - self.speed_mps
        max_delta = limit * dt
        if abs(delta) <= max_delta:
            self.speed_mps = command
        else:
            self.speed_mps += math.copysign(max_delta, delta)
        if abs(self.speed_mps) <= STOP_SNAP_MPS:
            self.speed_mps = 0.0
        self.accel_now = (self.speed_mps - prev) / dt
        self.position_m += self.speed_mps * dt
        if self.position_m < self.min_m:
            self.position_m = self.min_m
            self.speed_mps = 0.0
        elif self.position_m > self.max_m:
            self.position_m = self.max_m
            self.speed_mps = 0.0
        self.battery_soc = max(5.0, self.battery_soc - abs(self.speed_mps) * dt * 0.01)
