"""DAY43 persistent SERVICE MODE session (Owner-side).

Boot/process start → inactive (protected). Enter/exit via API without PARAM_SET
or Owner restart. Timed motor-test window pauses UGVSTOPC1 TX and emits
UGVSRVMT01 so Lua skips hold_throttle; STOP/GPIO immediately resumes cutoff.
"""
from __future__ import annotations

import math
import os
import threading
import time
import uuid


MT_WIRE = b"UGVSRVMT01"
MT_MAX_S = 5.0
DUTY_ABORT = 0.02
# Owner-side KEEP period must stay well under Lua permit_lease (2000 ms).
KEEP_PERIOD_S = 0.10


class ServiceMode:
    """In-memory, boot-scoped service session."""

    def __init__(self, *, boot_id: str, bench_mt, production=None, inhibit_file=None):
        self.lock = threading.RLock()
        self.boot_id = boot_id
        self.bench_mt = bench_mt
        self.production = production
        self.inhibit_file = inhibit_file
        self.active = False
        self.entered_at = None
        self.mt_until = None
        self.mt_motor = None
        self.mt_throttle_pct = None
        self.mt_request_id = None
        self.last_stop_reason = None
        self.suppress_cutoff = False
        # Bench RELEASE hold: Owner auto-KEEP while SERVICE MODE active.
        self.release_request_id = None
        self.release_actor_id = 43
        self.release_actor = "day43-bench"
        self.release_keep_at = None
        self.release_keep_ok = 0
        self.release_keep_fail = 0

    def status(self) -> dict:
        with self.lock:
            now = time.time()
            mt_remaining = None
            if self.mt_until is not None:
                mt_remaining = max(0.0, self.mt_until - now)
                if mt_remaining <= 0:
                    self._clear_mt_locked("MT_TIMEOUT")
                    mt_remaining = 0.0
            return {
                "service_mode": self.active,
                "boot_id": self.boot_id,
                "entered_at": self.entered_at,
                "motor_test_active": bool(self.mt_until and self.mt_until > now),
                "motor_test_motor": self.mt_motor,
                "motor_test_throttle_pct": self.mt_throttle_pct,
                "motor_test_remaining_s": mt_remaining,
                "suppress_cutoff_tx": self.suppress_cutoff,
                "last_stop_reason": self.last_stop_reason,
                "release_keep_active": bool(self.active and self.release_request_id),
                "release_request_id": self.release_request_id,
                "release_keep_ok": self.release_keep_ok,
                "release_keep_fail": self.release_keep_fail,
                "limits": {
                    "throttle_pct_max": getattr(self.bench_mt, "MAX_THROTTLE_PCT", 15.0),
                    "duration_s_max": MT_MAX_S,
                    "duty_abort": DUTY_ABORT,
                },
                "bench_enabled": bool(getattr(self.bench_mt, "enabled", False)),
            }

    def enter(self, *, actor_id=43, actor="day43-service") -> dict:
        with self.lock:
            if self.inhibit_file and not os.path.isfile(self.inhibit_file):
                return dict(ok=False, reason="INHIBIT_MISSING", service_mode=False)
            self.active = True
            self.entered_at = time.time()
            self.last_stop_reason = None
            self.bench_mt.enable(True)
            return dict(ok=True, state="ENTERED", **self.status())

    def exit(self, *, actor_id=43, actor="day43-service", request_id=None) -> dict:
        with self.lock:
            self._clear_mt_locked("SERVICE_EXIT")
            self._clear_release_locked()
            self.active = False
            self.entered_at = None
            self.bench_mt.enable(False)
            apply_reply = None
            if self.production is not None:
                rid = request_id or str(uuid.uuid4())
                try:
                    apply_reply = self.production.web_brake(
                        "BRAKE_APPLY", int(actor_id), str(actor), rid
                    )
                except Exception as exc:  # noqa: BLE001
                    apply_reply = {"error": type(exc).__name__}
            return dict(ok=True, state="EXITED", apply=apply_reply, **self.status())

    def stop_test(self, reason="STOP_TEST") -> dict:
        with self.lock:
            self._clear_mt_locked(reason)
            # Best-effort: queue zero-duration is not supported; clear permit only.
            return dict(ok=True, state="STOPPED", reason=reason, **self.status())

    def emergency_stop(self, reason="EMERGENCY_STOP") -> dict:
        """Unconditional: clear MT, stop RELEASE keep, APPLY brakes, exit service."""
        with self.lock:
            self._clear_mt_locked(reason)
            self._clear_release_locked()
            self.active = False
            self.entered_at = None
            self.bench_mt.enable(False)
            apply_reply = None
            if self.production is not None:
                try:
                    apply_reply = self.production.web_brake(
                        "BRAKE_APPLY", 43, "day43-service-stop", str(uuid.uuid4())
                    )
                except Exception as exc:  # noqa: BLE001
                    apply_reply = {"error": type(exc).__name__}
            return dict(ok=True, state="EMERGENCY", apply=apply_reply, **self.status())

    def note_release(self, request_id, *, actor_id=43, actor="day43-bench") -> None:
        """Arm Owner auto-KEEP after a successful BRAKE_RELEASE while in service."""
        with self.lock:
            if not self.active:
                return
            self.release_request_id = str(request_id)
            self.release_actor_id = int(actor_id)
            self.release_actor = str(actor)
            self.release_keep_at = None
            self.release_keep_ok = 0
            self.release_keep_fail = 0

    def note_apply(self) -> None:
        with self.lock:
            self._clear_release_locked()

    def tick_release_keep(self) -> dict:
        """Refresh WEB MANUAL KEEP lease from Owner tick (no external helper required)."""
        with self.lock:
            if not self.active or not self.release_request_id or self.production is None:
                return {"keep": False}
            now = time.time()
            if self.release_keep_at is not None and (now - self.release_keep_at) < KEEP_PERIOD_S:
                return {"keep": False, "throttled": True}
            rid = self.release_request_id
            actor_id = self.release_actor_id
            actor = self.release_actor
        try:
            reply = self.production.web_brake("BRAKE_WEB_KEEP", actor_id, actor, rid)
            with self.lock:
                self.release_keep_at = time.time()
                if isinstance(reply, dict) and reply.get("state") == "REQUESTED":
                    self.release_keep_ok += 1
                else:
                    self.release_keep_fail += 1
                return {"keep": True, "reply": reply}
        except Exception as exc:  # noqa: BLE001
            with self.lock:
                self.release_keep_fail += 1
                self.release_keep_at = time.time()
            return {"keep": False, "error": type(exc).__name__}

    def request_motor_test(self, motor, throttle_pct=5.0, duration_s=1.0, *, use_pwm=False) -> dict:
        with self.lock:
            if not self.active:
                return dict(ok=False, reason="SERVICE_MODE_INACTIVE")
            if self.mt_until and self.mt_until > time.time():
                return dict(ok=False, reason="MOTOR_TEST_ALREADY_ACTIVE")
            if not (isinstance(duration_s, (int, float)) and math.isfinite(duration_s)):
                return dict(ok=False, reason="DURATION_INVALID")
            duration_s = float(duration_s)
            if not (0 < duration_s <= MT_MAX_S):
                return dict(ok=False, reason="DURATION_LIMIT")
            reply = self.bench_mt.request_motor_test(
                motor, throttle_pct, duration_s, use_pwm=bool(use_pwm)
            )
            if not reply.get("ok"):
                return reply
            now = time.time()
            self.mt_until = now + duration_s
            self.mt_motor = str(motor).upper()
            self.mt_throttle_pct = float(throttle_pct)
            self.mt_request_id = reply.get("request_id")
            self.suppress_cutoff = True
            self.last_stop_reason = None
            return dict(reply, service_mode=True, mt_until=self.mt_until, use_pwm=bool(use_pwm))

    def suppress_cutoff_tx(self) -> bool:
        with self.lock:
            now = time.time()
            if self.mt_until is not None and self.mt_until <= now:
                self._clear_mt_locked("MT_TIMEOUT")
            return bool(self.suppress_cutoff)

    def tick(self, fd, encoder) -> dict:
        """Emit UGVSRVMT1 while window active; called from Owner bench_tick."""
        with self.lock:
            now = time.time()
            if self.mt_until is None:
                return {"mt_tx": False}
            remain = self.mt_until - now
            if remain <= 0:
                self._clear_mt_locked("MT_TIMEOUT")
                return {"mt_tx": False, "reason": "MT_TIMEOUT"}
            remain_ms = int(min(MT_MAX_S, max(0.001, remain)) * 1000)
            if remain_ms < 1:
                remain_ms = 1
            if remain_ms > 5000:
                remain_ms = 5000
            try:
                from pymavlink.dialects.v20 import ardupilotmega as mav

                packet = mav.MAVLink_named_value_int_message(
                    int(now * 1000) & 0xFFFFFFFF, MT_WIRE, remain_ms
                ).pack(encoder)
                if os.get_blocking(fd):
                    raise OSError("owner fd must be nonblocking")
                if os.write(fd, packet) != len(packet):
                    raise OSError("partial UGVSRVMT1 write")
                encoder.seq = (encoder.seq + 1) % 256
                return {"mt_tx": True, "remain_ms": remain_ms, "motor": self.mt_motor}
            except Exception as exc:  # noqa: BLE001
                self._clear_mt_locked(type(exc).__name__)
                return {"mt_tx": False, "error": type(exc).__name__, "wire": MT_WIRE.decode()}

    def _clear_mt_locked(self, reason: str) -> None:
        self.mt_until = None
        self.mt_motor = None
        self.mt_throttle_pct = None
        self.mt_request_id = None
        self.suppress_cutoff = False
        self.last_stop_reason = reason

    def _clear_release_locked(self) -> None:
        self.release_request_id = None
        self.release_keep_at = None
