"""Limited bench Motor Test + UGVB PARAM_SET via Owner serial FD.

Loopback-only. No second serial. No arbitrary MAVLink/CAN TX.
"""
from __future__ import annotations

import math
import threading
import time
import uuid


class BenchMotorTest:
    """Queue one gated MAVLink action onto the Owner bench_tick FD."""

    ALLOWED_MOTORS = {
        "C": 3,  # ThrottleLeft / SERVO2 / VESC ID=2 / ESC index 1
        "D": 4,  # ThrottleRight / SERVO3 / VESC ID=1 / ESC index 2
    }
    # Operator DAY43 limits: command ceiling 15% / 5s. Measured VESC |duty|
    # abort remains ±0.02 (±2%) and must not be bypassed by the higher throttle %.
    MAX_THROTTLE_PCT = 15.0
    MAX_DURATION_S = 5.0
    MAX_ABS_DUTY = 0.02
    # Rover motor_test_check skips RC calib when throttle_type == PWM (1).
    # Neutral 1500 + pct/100*500 → ≤1575 at 15%. Does not bypass Safety/prearm/armed gate.
    PWM_NEUTRAL = 1500
    PWM_SPAN = 500
    THROTTLE_TYPE_PERCENT = 0
    THROTTLE_TYPE_PWM = 1

    def __init__(self):
        self.lock = threading.RLock()
        self._pending = None
        self.last = None
        self.enabled = False

    def enable(self, enabled: bool) -> None:
        with self.lock:
            self.enabled = bool(enabled)
            if not self.enabled:
                self._pending = None

    def request_motor_test(
        self,
        motor: str,
        throttle_pct: float = 5.0,
        duration_s: float = 1.0,
        *,
        use_pwm: bool = False,
    ):
        motor = str(motor).upper().strip()
        if motor not in self.ALLOWED_MOTORS:
            return dict(ok=False, reason="MOTOR_NOT_ALLOWED")
        if not (isinstance(throttle_pct, (int, float)) and math.isfinite(throttle_pct)):
            return dict(ok=False, reason="THROTTLE_INVALID")
        if not (0 < float(throttle_pct) <= self.MAX_THROTTLE_PCT):
            return dict(ok=False, reason="THROTTLE_LIMIT")
        if not (isinstance(duration_s, (int, float)) and math.isfinite(duration_s)):
            return dict(ok=False, reason="DURATION_INVALID")
        if not (0 < float(duration_s) <= self.MAX_DURATION_S):
            return dict(ok=False, reason="DURATION_LIMIT")
        throttle_type = self.THROTTLE_TYPE_PWM if use_pwm else self.THROTTLE_TYPE_PERCENT
        with self.lock:
            if not self.enabled:
                return dict(ok=False, reason="BENCH_SERVICE_DISABLED")
            if self._pending is not None:
                return dict(ok=False, reason="BENCH_ACTION_BUSY")
            req_id = uuid.uuid4().hex
            self._pending = dict(
                kind="MOTOR_TEST",
                id=req_id,
                motor=motor,
                instance=self.ALLOWED_MOTORS[motor],
                throttle_pct=float(throttle_pct),
                duration_s=float(duration_s),
                throttle_type=int(throttle_type),
                use_pwm=bool(use_pwm),
                queued_at=time.time(),
            )
            return dict(ok=True, request_id=req_id, pending=dict(self._pending))

    def request_param_set(self, name: str, value: float):
        allowed = {"UGVB_APPLY_ONLY": (0.0, 1.0), "UGVB_SERVICE": (0.0, 3.0)}
        if name not in allowed:
            return dict(ok=False, reason="PARAM_NOT_ALLOWED")
        if not (isinstance(value, (int, float)) and math.isfinite(value)):
            return dict(ok=False, reason="PARAM_VALUE_INVALID")
        lo, hi = allowed[name]
        if not (lo <= float(value) <= hi):
            return dict(ok=False, reason="PARAM_VALUE_LIMIT")
        with self.lock:
            if not self.enabled:
                return dict(ok=False, reason="BENCH_SERVICE_DISABLED")
            if self._pending is not None:
                return dict(ok=False, reason="BENCH_ACTION_BUSY")
            req_id = uuid.uuid4().hex
            self._pending = dict(
                kind="PARAM_SET",
                id=req_id,
                name=name,
                value=float(value),
                queued_at=time.time(),
            )
            return dict(ok=True, request_id=req_id, pending=dict(self._pending))

    def request_scripting_restart(self):
        """Rover 4.7.2 MAV_CMD_SCRIPTING param1=3 (stop+restart). No SCR_ENABLE write."""
        with self.lock:
            if not self.enabled:
                return dict(ok=False, reason="BENCH_SERVICE_DISABLED")
            if self._pending is not None:
                return dict(ok=False, reason="BENCH_ACTION_BUSY")
            req_id = uuid.uuid4().hex
            self._pending = dict(
                kind="SCRIPTING_RESTART",
                id=req_id,
                queued_at=time.time(),
            )
            return dict(ok=True, request_id=req_id, pending=dict(self._pending))

    def status(self):
        with self.lock:
            return dict(
                enabled=self.enabled,
                pending=None if self._pending is None else dict(self._pending),
                last=None if self.last is None else dict(self.last),
            )

    def tick(self, fd, encoder, *, guards: dict):
        """Called from Owner bench_tick with sole serial FD."""
        with self.lock:
            pending = self._pending
            enabled = self.enabled
            if pending is None:
                return
            self._pending = None
        if not enabled:
            self._finish(pending, ok=False, reason="BENCH_SERVICE_DISABLED")
            return
        reason = self._guard_reason(guards)
        if reason:
            self._finish(pending, ok=False, reason=reason)
            return
        try:
            from pymavlink.dialects.v20 import ardupilotmega as mav
            import os

            if pending["kind"] == "MOTOR_TEST":
                throttle_type = int(pending.get("throttle_type", self.THROTTLE_TYPE_PERCENT))
                if throttle_type == self.THROTTLE_TYPE_PWM:
                    # Supported alt: skip RC calib check; still requires MOTORTEST arm for DroneCAN.
                    throttle_value = float(
                        int(
                            self.PWM_NEUTRAL
                            + (float(pending["throttle_pct"]) / 100.0) * self.PWM_SPAN
                        )
                    )
                else:
                    throttle_value = float(pending["throttle_pct"])
                msg = mav.MAVLink_command_long_message(
                    1,
                    1,
                    mav.MAV_CMD_DO_MOTOR_TEST,
                    0,
                    float(pending["instance"]),
                    float(throttle_type),
                    throttle_value,
                    float(pending["duration_s"]),
                    0.0,
                    0.0,
                    0.0,
                )
            elif pending["kind"] == "PARAM_SET":
                msg = mav.MAVLink_param_set_message(
                    1,
                    1,
                    pending["name"].encode("ascii"),
                    float(pending["value"]),
                    mav.MAV_PARAM_TYPE_REAL32,
                )
            elif pending["kind"] == "SCRIPTING_RESTART":
                # MAV_CMD_SCRIPTING=42701, SCRIPTING_CMD_STOP_AND_RESTART=3
                msg = mav.MAVLink_command_long_message(
                    1,
                    1,
                    42701,
                    0,
                    3.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                    0.0,
                )
            else:
                self._finish(pending, ok=False, reason="UNKNOWN_ACTION")
                return
            if os.get_blocking(fd):
                raise OSError("owner fd must be nonblocking")
            packet = msg.pack(encoder)
            if os.write(fd, packet) != len(packet):
                raise OSError("partial Owner frame")
            encoder.seq = (encoder.seq + 1) % 256
            # ok=True means Owner FD TX only — not COMMAND_ACK / soft_armed / VESC motion.
            self._finish(
                pending,
                ok=True,
                reason=None,
                sent_at=time.time(),
                tx_only=True,
                throttle_type=int(pending.get("throttle_type", self.THROTTLE_TYPE_PERCENT))
                if pending.get("kind") == "MOTOR_TEST"
                else None,
            )
        except Exception as exc:  # noqa: BLE001 - surface to last status
            self._finish(pending, ok=False, reason=type(exc).__name__)

    def _guard_reason(self, guards: dict):
        if not isinstance(guards, dict):
            return "GUARDS_UNAVAILABLE"
        required_true = (
            "service_enabled",
            "sole_serial",
            "disarmed",
            "inhibit",
            "hold_mode",
        )
        for key in required_true:
            if guards.get(key) is not True:
                return f"GUARD_{key.upper()}_FAILED"
        if guards.get("stop_latched") is not True:
            # WEB MANUAL service keeps STOP latch by design.
            return "GUARD_STOP_LATCH_REQUIRED"
        return None

    def _finish(self, pending, *, ok, reason, sent_at=None, **extra):
        with self.lock:
            row = dict(pending, ok=ok, reason=reason, finished_at=time.time(), sent_at=sent_at)
            row.update(extra)
            self.last = row
