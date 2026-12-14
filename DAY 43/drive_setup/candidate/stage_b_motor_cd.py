#!/usr/bin/env python3
"""DAY43 Stage B: physical Motor Test C then D under SERVICE MODE.

Requires operator-confirmed physical RELEASE. Abort on |duty|>0.02, fault, etc.
Ends with APPLY + service exit. No VESC config writes.
"""
from __future__ import annotations

import json
import math
import time
import urllib.request
import uuid
from pathlib import Path

RESULT = Path("/tmp/day43-stage-b-motor-cd.json")
DUTY_ABORT = 0.02


def http(method, url, data=None, timeout=15):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def brake_pwm():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {}


def service_status():
    return http("GET", "http://127.0.0.1:8084/api/service/status")


def telemetry():
    return http("GET", "http://127.0.0.1:8084/api/service/telemetry")


def production():
    return http("GET", "http://127.0.0.1:8084/api/production-stop")


def vesc_side(tel, side):
    """Normalize left/right VESC snapshot."""
    key = "left" if side == "left" else "right"
    raw = tel.get(key)
    if not isinstance(raw, dict):
        # try nested vesc_rtdata shape via 8082
        try:
            t2 = http("GET", "http://127.0.0.1:8082/api/telemetry")
            vr = t2.get("vesc_rtdata") or {}
            raw = vr.get(key) or {}
        except Exception:
            raw = {}
    if not isinstance(raw, dict):
        raw = {}
    duty = raw.get("duty_now")
    if duty is None:
        duty = raw.get("duty")
    rpm = raw.get("rpm")
    if rpm is None:
        rpm = raw.get("erpm")
    return {
        "rpm": rpm,
        "duty": duty,
        "current_motor": raw.get("current_motor") or raw.get("avg_motor_current"),
        "current_in": raw.get("current_in") or raw.get("avg_input_current"),
        "v_in": raw.get("v_in") or raw.get("voltage"),
        "fault": raw.get("fault_code") if "fault_code" in raw else raw.get("fault"),
        "raw_keys": sorted(raw.keys())[:40],
    }


def snap(tag):
    pwm = brake_pwm()
    st = service_status()
    tel = telemetry()
    prod = production()
    return {
        "tag": tag,
        "t": time.time(),
        "service_mode": st.get("service_mode"),
        "motor_test_active": st.get("motor_test_active"),
        "release_keep_active": st.get("release_keep_active"),
        "stop_latch": prod.get("stop_latch"),
        "phase": prod.get("brake_release"),
        "pwm": {
            "s5": pwm.get("servo5_raw_us"),
            "s6": pwm.get("servo6_raw_us"),
            "cmd": pwm.get("brake_command"),
        },
        "left": vesc_side(tel, "left"),
        "right": vesc_side(tel, "right"),
        "armed": tel.get("armed"),
    }


def precheck_ok(s):
    if not s.get("service_mode"):
        return False, "SERVICE_MODE_INACTIVE"
    s5, s6 = s["pwm"]["s5"], s["pwm"]["s6"]
    if s5 in (None, 999) or s6 in (None, 999):
        return False, f"PWM_NOT_RELEASE:{s5}/{s6}"
    if not (s5 >= 1599 and s6 >= 1599):
        return False, f"PWM_LOW:{s5}/{s6}"
    return True, None


def emergency(result, reason):
    result["abort_reason"] = reason
    try:
        http(
            "POST",
            "http://127.0.0.1:8084/api/service/stop",
            {"emergency": True, "reason": reason},
        )
    except Exception as exc:
        result["emergency_error"] = str(exc)
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
    except Exception:
        pass
    try:
        http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
    except Exception:
        pass
    result["final"] = snap("abort_final")
    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    raise SystemExit(reason)


def duty_abs(side):
    d = side.get("duty")
    if d is None:
        return None
    try:
        return abs(float(d))
    except (TypeError, ValueError):
        return None


def rpm_val(side):
    r = side.get("rpm")
    if r is None:
        return None
    try:
        return float(r)
    except (TypeError, ValueError):
        return None


def wait_mt_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")


def run_motor(motor, throttle_pct, duration_s, result, label):
    # Precheck before each shot
    s = snap(f"pre_{label}")
    ok, reason = precheck_ok(s)
    if not ok:
        emergency(result, reason)

    before = s
    samples = []
    t0 = time.time()
    reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {
            "motor": motor,
            "throttle_pct": throttle_pct,
            "duration_s": duration_s,
        },
    )
    print("MT_REQ", label, reply, flush=True)
    if not reply.get("ok"):
        emergency(result, f"MT_REJECTED_{label}:{reply}")

    # Sample during/after window
    deadline = time.time() + duration_s + 2.5
    peak_rpm = 0.0
    peak_duty = 0.0
    saw_spin = False
    while time.time() < deadline:
        tel = telemetry()
        left = vesc_side(tel, "left")
        right = vesc_side(tel, "right")
        side = left if motor == "C" else right
        other = right if motor == "C" else left
        da = duty_abs(side)
        ra = rpm_val(side)
        samples.append(
            {
                "t": time.time() - t0,
                "side": side,
                "other": other,
                "pwm": {
                    "s5": brake_pwm().get("servo5_raw_us"),
                    "s6": brake_pwm().get("servo6_raw_us"),
                },
            }
        )
        if da is not None:
            peak_duty = max(peak_duty, da)
            if da > DUTY_ABORT + 1e-9:
                # Measured VESC |duty| abort ceiling
                http("POST", "http://127.0.0.1:8084/api/service/stop", {"reason": "DUTY_ABORT"})
                emergency(result, f"DUTY_ABORT_{label}:{da}")
        if ra is not None:
            peak_rpm = max(peak_rpm, abs(ra))
            if abs(ra) >= 30:  # conservative spin detect (erpm/rpm scale dependent)
                saw_spin = True
        fault = side.get("fault")
        if fault not in (None, 0, "0", 0.0):
            http("POST", "http://127.0.0.1:8084/api/service/stop", {"reason": "VESC_FAULT"})
            emergency(result, f"FAULT_{label}:{fault}")
        # Brakes must stay released
        pwm = brake_pwm()
        if pwm.get("servo5_raw_us") == 999 or pwm.get("servo6_raw_us") == 999:
            emergency(result, f"BRAKES_REAPPLY_DURING_{label}")
        time.sleep(0.15)

    done = wait_mt_done(8)
    # Wait for coast/stop
    stop_t0 = time.time()
    stopped = False
    stop_samples = []
    while time.time() - stop_t0 < 8:
        tel = telemetry()
        left = vesc_side(tel, "left")
        right = vesc_side(tel, "right")
        rl, rr = rpm_val(left), rpm_val(right)
        stop_samples.append({"t": time.time() - stop_t0, "left_rpm": rl, "right_rpm": rr})
        def near0(x):
            return x is None or abs(x) < 30
        if near0(rl) and near0(rr):
            # require two consecutive quiet samples
            if len(stop_samples) >= 2:
                prev = stop_samples[-2]
                if near0(prev.get("left_rpm")) and near0(prev.get("right_rpm")):
                    stopped = True
                    break
        time.sleep(0.2)

    after = snap(f"post_{label}")
    stop_time_s = None
    if stopped and stop_samples:
        stop_time_s = stop_samples[-1]["t"]

    # Direction from sign of peak rpm during samples
    direction = None
    for sm in samples:
        r = rpm_val(sm["side"])
        if r is not None and abs(r) >= 30:
            direction = "FWD" if r > 0 else "REV"
            break

    out = {
        "motor": motor,
        "throttle_pct": throttle_pct,
        "duration_s": duration_s,
        "request": reply,
        "last": (done or {}).get("last"),
        "before": before,
        "after": after,
        "peak_rpm_abs": peak_rpm,
        "peak_duty_abs": peak_duty,
        "physical_spin_observed": bool(saw_spin or peak_rpm >= 30),
        "direction": direction,
        "stopped_both": stopped,
        "stop_time_s": stop_time_s,
        "samples_n": len(samples),
        "sample_peak": max(samples, key=lambda x: abs(rpm_val(x["side"]) or 0), default=None),
        "stop_samples_tail": stop_samples[-5:],
    }
    print(
        "MT_DONE",
        label,
        "spin",
        out["physical_spin_observed"],
        "peak_rpm",
        peak_rpm,
        "peak_duty",
        peak_duty,
        "stopped",
        stopped,
        flush=True,
    )
    return out


def main():
    result = {
        "stage": "B",
        "motor_test_executed": True,
        "operator_confirm": "brakes_physically_released_both",
        "runs": [],
    }
    pre = snap("precheck")
    result["precheck"] = pre
    print("PRECHECK", json.dumps(pre["pwm"], ensure_ascii=False), pre.get("service_mode"), flush=True)
    ok, reason = precheck_ok(pre)
    if not ok:
        result["motor_test_executed"] = False
        emergency(result, reason)

    # Ensure service still entered (do not re-PARAM_SET)
    if not service_status().get("service_mode"):
        ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
        result["reenter"] = ent
        if not ent.get("ok"):
            emergency(result, f"ENTER_FAILED:{ent}")

    # --- C at 5% / 1.0s conservative ---
    c1 = run_motor("C", 5.0, 1.0, result, "C_5pct_1s")
    result["runs"].append(c1)
    if not c1["stopped_both"]:
        emergency(result, "C_NOT_STOPPED")

    # Ramp decision: if spin observed, one step up on C (8%) short; else record no-spin and still do D at 5%
    if c1["physical_spin_observed"]:
        c2 = run_motor("C", 8.0, 1.0, result, "C_8pct_1s")
        result["runs"].append(c2)
        if not c2["stopped_both"]:
            emergency(result, "C_RAMP_NOT_STOPPED")
    else:
        result["c_no_spin_at_5pct"] = True
        result["c_note"] = (
            "На 5%/1s оберт за телеметрією не зафіксовано (RPM peak <30). "
            "Не крутимо сліпо до 15%. Переходимо до D на мінімумі."
        )

    # --- D at 5% / 1.0s ---
    d1 = run_motor("D", 5.0, 1.0, result, "D_5pct_1s")
    result["runs"].append(d1)
    if not d1["stopped_both"]:
        emergency(result, "D_NOT_STOPPED")

    if d1["physical_spin_observed"]:
        d2 = run_motor("D", 8.0, 1.0, result, "D_8pct_1s")
        result["runs"].append(d2)
        if not d2["stopped_both"]:
            emergency(result, "D_RAMP_NOT_STOPPED")
    else:
        result["d_no_spin_at_5pct"] = True

    # Final stop confirm
    time.sleep(0.5)
    final_tel = snap("before_apply")
    result["before_apply"] = final_tel

    # APPLY + exit SERVICE MODE
    apply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"actor_id": 43, "request_id": str(uuid.uuid4())},
    )
    result["apply"] = apply
    ex = http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
    result["exit"] = ex
    time.sleep(1.0)
    final = snap("final")
    result["final"] = final
    result["ok"] = (
        final.get("service_mode") is False
        and final["pwm"]["s5"] == 999
        and final["pwm"]["s6"] == 999
    )
    result["summary"] = {
        "C_spin": any(r.get("physical_spin_observed") for r in result["runs"] if r["motor"] == "C"),
        "D_spin": any(r.get("physical_spin_observed") for r in result["runs"] if r["motor"] == "D"),
        "C_peak_rpm": max((r.get("peak_rpm_abs") or 0) for r in result["runs"] if r["motor"] == "C"),
        "D_peak_rpm": max((r.get("peak_rpm_abs") or 0) for r in result["runs"] if r["motor"] == "D"),
        "C_peak_duty": max((r.get("peak_duty_abs") or 0) for r in result["runs"] if r["motor"] == "C"),
        "D_peak_duty": max((r.get("peak_duty_abs") or 0) for r in result["runs"] if r["motor"] == "D"),
        "final_pwm": final["pwm"],
        "service_mode": final.get("service_mode"),
    }
    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result["summary"], indent=2, ensure_ascii=False), flush=True)
    print("OK", result["ok"], flush=True)
    if not result["ok"]:
        raise SystemExit("FINAL_STATE_NOT_PROTECTED")


if __name__ == "__main__":
    main()
