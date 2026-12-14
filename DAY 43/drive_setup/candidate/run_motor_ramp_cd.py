#!/usr/bin/env python3
"""Ramp DO_MOTOR_TEST C then D: 5% → … → ≤15%, timeout ≤5s, |duty|≤0.02.

Does NOT clear STOP cutoff. Requires an already-established legitimate traction
path that produces measurable VESC duty under DO_MOTOR_TEST; otherwise exits
with TRACTION_PERMISSION_BLOCKER without sending ramp steps above the probe.
"""
from __future__ import annotations

import json
import time
import urllib.request
import uuid
from pathlib import Path

RESULT = Path("/tmp/day43-motor-ramp-cd.json")
RAMP_PCT = (5.0, 7.0, 10.0, 12.0, 15.0)
STEP_DURATION_S = 1.0  # short steps; raise toward 5s only when duty responds safely
MAX_DURATION_S = 5.0
MAX_ABS_DUTY = 0.02


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def telemetry():
    d = http("GET", "http://127.0.0.1:8082/api/telemetry")
    vr = d.get("vesc_rtdata") or {}
    out = {}
    for side in ("left", "right"):
        x = vr.get(side) or {}
        out[side] = {
            k: x.get(k)
            for k in (
                "state",
                "vesc_id",
                "rpm",
                "duty",
                "voltage_v",
                "motor_current_a",
                "battery_current_a",
                "fault_code",
                "age_s",
            )
        }
    out["sole"] = vr.get("sole_serial_owner")
    out["armed"] = d.get("armed")
    return out


def brake_pwm():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {}


def wait_bench_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.05)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")


def wait_stop(timeout=6.0):
    end = time.time() + timeout
    while time.time() < end:
        tel = telemetry()
        if abs(float(tel["left"].get("rpm") or 0)) < 1 and abs(
            float(tel["right"].get("rpm") or 0)
        ) < 1:
            return True, tel
        time.sleep(0.08)
    return False, telemetry()


def peak_duty(samples, side):
    return max(abs(float(s[side].get("duty") or 0)) for s in samples) if samples else 0.0


def run_step(motor, throttle_pct, duration_s, result):
    before = telemetry()
    t0 = time.time()
    reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {
            "motor": motor,
            "throttle_pct": float(throttle_pct),
            "duration_s": float(duration_s),
        },
    )
    if not reply.get("ok"):
        raise SystemExit(f"STEP_REJECT:{motor}:{throttle_pct}:{reply}")
    samples = []
    end = time.time() + float(duration_s) + 0.6
    while time.time() < end:
        s = telemetry()
        for side in ("left", "right"):
            duty = abs(float(s[side].get("duty") or 0))
            if duty > MAX_ABS_DUTY:
                http(
                    "POST",
                    "http://127.0.0.1:8084/api/bench/brakes/apply",
                    {"request_id": str(uuid.uuid4())},
                )
                raise SystemExit(f"DUTY_LIMIT:{motor}:{side}:{duty}")
            if s[side].get("fault_code") not in (None, 0, 0.0):
                http(
                    "POST",
                    "http://127.0.0.1:8084/api/bench/brakes/apply",
                    {"request_id": str(uuid.uuid4())},
                )
                raise SystemExit(f"FAULT:{motor}:{side}:{s[side].get('fault_code')}")
        samples.append({"t": time.time() - t0, **s})
        time.sleep(0.1)
    st = wait_bench_done()
    stopped, after = wait_stop()
    step = {
        "motor": motor,
        "throttle_pct": throttle_pct,
        "duration_s": duration_s,
        "req": reply,
        "status_last": st.get("last"),
        "before": before,
        "after": after,
        "peak_duty_l": peak_duty(samples, "left"),
        "peak_duty_r": peak_duty(samples, "right"),
        "peak_rpm_l": max(abs(float(s["left"].get("rpm") or 0)) for s in samples),
        "peak_rpm_r": max(abs(float(s["right"].get("rpm") or 0)) for s in samples),
        "stopped": stopped,
        "samples": samples,
    }
    result.setdefault("steps", []).append(step)
    print(
        "STEP",
        motor,
        throttle_pct,
        "duty_l",
        step["peak_duty_l"],
        "duty_r",
        step["peak_duty_r"],
        "rpm",
        step["peak_rpm_l"],
        step["peak_rpm_r"],
        "stopped",
        stopped,
        flush=True,
    )
    return step


def traction_permission_probe(result):
    """One 5%/1s probe: need measurable |duty| or |rpm| response on the commanded side."""
    pwm = brake_pwm()
    if pwm.get("servo5_raw_us") != 2000 or pwm.get("servo6_raw_us") != 2000:
        result["blocker"] = f"BRAKES_NOT_RELEASED:{pwm}"
        return False
    step = run_step("C", 5.0, 1.0, result)
    result["probe"] = step
    # Legitimate traction for VESC path shows non-idle duty or RPM on left (C).
    if step["peak_duty_l"] < 0.005 and step["peak_rpm_l"] < 1.0:
        result["blocker"] = (
            "TRACTION_PERMISSION_BLOCKER: DO_MOTOR_TEST TX may succeed, but VESC "
            "duty/RPM stay ~0. Installed ugv_brake STOP cutoff tick_cutoff() always "
            "request_cutoff()+hold_throttle(); WEB MANUAL also hold_throttle each tick. "
            "No existing bench/service permit clears cutoff without changing fail-closed "
            "semantics (new mechanism / bypass). Duty abort ±0.02 preserved; throttle "
            "ceiling updated to 15%/5s in code only."
        )
        return False
    return True


def ramp_motor(motor, result):
    for pct in RAMP_PCT:
        duration = STEP_DURATION_S if pct <= 10 else min(MAX_DURATION_S, 2.0)
        step = run_step(motor, pct, duration, result)
        if not step["stopped"]:
            raise SystemExit(f"NO_STOP:{motor}:{pct}")
        # Stop ramp early if duty is already near the hard limit.
        peak = max(step["peak_duty_l"], step["peak_duty_r"])
        if peak >= MAX_ABS_DUTY * 0.9:
            result.setdefault("notes", []).append(
                f"{motor}: stopped ramp at {pct}% near duty limit {peak}"
            )
            break
        time.sleep(0.4)


def main():
    result = {
        "limits": {
            "throttle_cmd_max_pct": 15.0,
            "timeout_max_s": 5.0,
            "duty_abort": MAX_ABS_DUTY,
            "ramp_pct": list(RAMP_PCT),
            "note": "duty ±0.02 wins over throttle 15% — never bypass duty abort",
        },
        "steps": [],
    }
    if not traction_permission_probe(result):
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print("BLOCKER", result["blocker"], flush=True)
        raise SystemExit(result["blocker"])
    ramp_motor("C", result)
    stopped, mid = wait_stop()
    result["between"] = {"stopped": stopped, "telemetry": mid}
    if not stopped:
        raise SystemExit("NO_STOP_BETWEEN")
    ramp_motor("D", result)
    stopped, after = wait_stop()
    result["after_d"] = {"stopped": stopped, "telemetry": after}
    result["ok"] = True
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK", flush=True)


if __name__ == "__main__":
    main()
