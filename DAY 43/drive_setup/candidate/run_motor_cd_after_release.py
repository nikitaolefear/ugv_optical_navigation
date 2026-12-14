#!/usr/bin/env python3
"""Bench Motor Test C then D while RELEASE/KEEP holds 2000/2000.

Assumes service WEB MANUAL RELEASE already active and KEEP lease running.
No VESC config change. Sole Owner serial only. Restores APPLY + HOLD-only after.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
RESULT = Path("/tmp/day43-motor-cd-result.json")
KEEP_PID = Path("/tmp/day43-keep-lease.pid")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")

# Measured VESC duty abort (±0.02). Throttle command ceiling may be 15%, but
# actual |duty| must stay within this limit — never bypass.
MAX_ABS_DUTY = 0.02
MAX_ABS_DUTY_OTHER = 0.02


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw.decode() or "{}")
        except Exception:
            return e.code, {"raw": raw.decode(errors="replace")[:400]}
    except Exception as e:
        return None, {"error": str(e)}


def telemetry():
    _, d = http("GET", "http://127.0.0.1:8082/api/telemetry")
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
    out["flight_mode"] = d.get("flight_mode")
    return out


def production():
    return http("GET", "http://127.0.0.1:8084/api/production-stop")[1]


def diagnostics():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")[1]


def brake_pwm():
    return diagnostics().get("brake_pwm") or {}


def wait_bench_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.05)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")[1]


def wait_stop(timeout=6.0):
    end = time.time() + timeout
    while time.time() < end:
        tel = telemetry()
        lr = abs(float(tel["left"].get("rpm") or 0))
        rr = abs(float(tel["right"].get("rpm") or 0))
        if lr < 1 and rr < 1:
            return True, tel, time.time()
        time.sleep(0.08)
    return False, telemetry(), None


def emergency_apply(reason, result):
    print("EMERGENCY_APPLY", reason, flush=True)
    http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
    result["emergency"] = reason
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    raise SystemExit(f"EMERGENCY:{reason}")


def check_abort(sample, motor, result):
    left, right = sample["left"], sample["right"]
    for side, x in (("left", left), ("right", right)):
        if x.get("state") not in (None, "FRESH") and x.get("state") != "FRESH":
            # allow FRESH only for live RTData
            if x.get("state") not in ("FRESH",):
                emergency_apply(f"RTDATA_STATE_{side}:{x.get('state')}", result)
        if x.get("fault_code") not in (None, 0, 0.0):
            emergency_apply(f"FAULT_{side}:{x.get('fault_code')}", result)
        duty = abs(float(x.get("duty") or 0))
        if duty > MAX_ABS_DUTY:
            emergency_apply(f"DUTY_HIGH_{side}:{duty}", result)
        age = x.get("age_s")
        if age is not None and float(age) > 1.5:
            emergency_apply(f"RTDATA_STALE_{side}:{age}", result)
    if sample.get("sole") is not True:
        emergency_apply(f"SOLE_LOST:{sample.get('sole')}", result)
    # wrong-side duty during commanded motor
    if motor == "C":
        other = abs(float(right.get("duty") or 0))
        if other > MAX_ABS_DUTY_OTHER and abs(float(left.get("duty") or 0)) < 0.01:
            emergency_apply(f"WRONG_SIDE_C_right_duty:{other}", result)
    if motor == "D":
        other = abs(float(left.get("duty") or 0))
        if other > MAX_ABS_DUTY_OTHER and abs(float(right.get("duty") or 0)) < 0.01:
            emergency_apply(f"WRONG_SIDE_D_left_duty:{other}", result)


def motor_test(motor, result):
    before = telemetry()
    pwm = brake_pwm()
    if pwm.get("servo5_raw_us") != 2000 or pwm.get("servo6_raw_us") != 2000:
        emergency_apply(f"BRAKES_NOT_RELEASED:{pwm}", result)
    t0 = time.time()
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {"motor": motor, "throttle_pct": 5, "duration_s": 1},
    )
    print(f"MOTOR_{motor}_REQ", code, reply, flush=True)
    if not reply.get("ok"):
        emergency_apply(f"MOTOR_{motor}_REJECT:{reply}", result)
    samples = []
    end = time.time() + 1.6
    while time.time() < end:
        s = telemetry()
        check_abort(s, motor, result)
        samples.append({"t": time.time() - t0, **s})
        time.sleep(0.1)
    st = wait_bench_done()
    stopped, after, stop_at = wait_stop()
    check_abort(after, motor, result)
    peak = {
        "left": {"duty": 0.0, "rpm": 0.0, "i_motor": 0.0, "i_batt": 0.0, "voltage": 0.0},
        "right": {"duty": 0.0, "rpm": 0.0, "i_motor": 0.0, "i_batt": 0.0, "voltage": 0.0},
    }
    faults = {"left": set(), "right": set()}
    for s in samples + [{"left": after["left"], "right": after["right"]}]:
        for side in ("left", "right"):
            x = s[side]
            peak[side]["duty"] = max(peak[side]["duty"], abs(float(x.get("duty") or 0)))
            peak[side]["rpm"] = max(peak[side]["rpm"], abs(float(x.get("rpm") or 0)))
            peak[side]["i_motor"] = max(
                peak[side]["i_motor"], abs(float(x.get("motor_current_a") or 0))
            )
            peak[side]["i_batt"] = max(
                peak[side]["i_batt"], abs(float(x.get("battery_current_a") or 0))
            )
            if x.get("voltage_v") is not None:
                peak[side]["voltage"] = float(x.get("voltage_v") or 0)
            faults[side].add(x.get("fault_code"))
    stop_delay = None if stop_at is None else max(0.0, stop_at - t0 - 1.0)
    return {
        "motor": motor,
        "mapping": (
            {"servo": "SERVO2", "vesc_id": 2, "mp": "Test Motor C"}
            if motor == "C"
            else {"servo": "SERVO3", "vesc_id": 1, "mp": "Test Motor D"}
        ),
        "req_code": code,
        "req": reply,
        "status_last": (st or {}).get("last"),
        "before": before,
        "after": after,
        "peak": peak,
        "fault_codes_seen": {k: sorted(v, key=lambda x: str(x)) for k, v in faults.items()},
        "stopped": stopped,
        "stop_at": stop_at,
        "stop_delay_after_cmd_s": stop_delay,
        "elapsed_s": time.time() - t0,
        "sample_count": len(samples),
        "samples": samples,
        "brake_pwm_during": brake_pwm(),
    }


def restore_protected(result):
    # Kill KEEP
    if KEEP_PID.exists():
        try:
            pid = int(KEEP_PID.read_text(encoding="ascii").strip())
            os.kill(pid, signal.SIGTERM)
            result.setdefault("restore", []).append({"killed_keep": pid})
        except Exception as e:
            result.setdefault("restore", []).append({"keep_kill_error": str(e)})
        KEEP_PID.unlink(missing_ok=True)
    subprocess.call(["pkill", "-f", "day43-keep-lease.py"])

    http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
    time.sleep(0.4)

    for name, value in (("UGVB_SERVICE", 0.0), ("UGVB_APPLY_ONLY", 1.0)):
        code, reply = http(
            "POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value}
        )
        st = wait_bench_done()
        result.setdefault("restore", []).append(
            {"param_set": name, "code": code, "reply": reply, "last": st.get("last")}
        )
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    st = wait_bench_done(15)
    result.setdefault("restore", []).append(
        {"scripting_restart": {"code": code, "reply": reply, "last": st.get("last")}}
    )
    time.sleep(2.0)

    if DROPIN.exists():
        DROPIN.unlink()
        result.setdefault("restore", []).append({"removed_dropin": str(DROPIN)})
    subprocess.check_call(["systemctl", "daemon-reload"])
    subprocess.check_call(["systemctl", "restart", "ugv-hmi.service"])
    time.sleep(3.5)

    # wait owner
    deadline = time.time() + 40
    prod = None
    while time.time() < deadline:
        code, prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        if code == 200 and isinstance(prod, dict) and "stop_latch" in prod:
            break
        time.sleep(0.4)
    pwm = brake_pwm()
    tel = telemetry()
    result["final"] = {
        "stop_latch": (prod or {}).get("stop_latch"),
        "brake_release": (prod or {}).get("brake_release"),
        "web_brake": (prod or {}).get("web_brake"),
        "movement_allowed": (prod or {}).get("movement_allowed"),
        "armed": tel.get("armed"),
        "sole": tel.get("sole"),
        "pwm": {
            "servo5_raw_us": pwm.get("servo5_raw_us"),
            "servo6_raw_us": pwm.get("servo6_raw_us"),
            "brake_command": pwm.get("brake_command"),
        },
        "telemetry": tel,
        "owner_active": subprocess.check_output(
            ["systemctl", "is-active", "ugv-hmi.service"], text=True
        ).strip(),
        "cmdline": subprocess.check_output(
            ["pgrep", "-af", "stop_latch_test.hold_runner"], text=True
        ).strip(),
    }
    return result["final"]


def main():
    result = {
        "boot": BOOT,
        "operator_l_r_confirmed": True,
        "base_sha": "2454eba706d5de1c93d4837d1fdb1881e3249397",
        "steps": [],
    }
    pwm = brake_pwm()
    tel = telemetry()
    prod = production()
    pre = {
        "pwm": {
            "servo5_raw_us": pwm.get("servo5_raw_us"),
            "servo6_raw_us": pwm.get("servo6_raw_us"),
            "brake_command": pwm.get("brake_command"),
        },
        "brake_release": prod.get("brake_release"),
        "sole": tel.get("sole"),
        "armed": tel.get("armed"),
        "keep_alive": KEEP_PID.exists()
        and Path(f"/proc/{KEEP_PID.read_text(encoding='ascii').strip()}").exists(),
        "rpm_l": (tel.get("left") or {}).get("rpm"),
        "rpm_r": (tel.get("right") or {}).get("rpm"),
    }
    result["precheck"] = pre
    print("PRECHECK", json.dumps(pre, ensure_ascii=False), flush=True)
    if (
        pre["pwm"]["servo5_raw_us"] != 2000
        or pre["pwm"]["servo6_raw_us"] != 2000
        or pre["brake_release"] != "BENCH_RELEASE"
        or pre["sole"] is not True
    ):
        result["blocker"] = f"PRECHECK_FAIL:{pre}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    # Motor C
    c = motor_test("C", result)
    result["motor_C"] = c
    print(
        "MOTOR_C",
        "peak",
        c["peak"],
        "stopped",
        c["stopped"],
        "status",
        c.get("status_last"),
        flush=True,
    )
    if not c["stopped"]:
        emergency_apply("NO_STOP_AFTER_C", result)
    if not c.get("status_last", {}).get("ok"):
        emergency_apply(f"MOTOR_C_TX_FAIL:{c.get('status_last')}", result)

    time.sleep(0.3)
    stopped, mid, _ = wait_stop(timeout=3)
    result["between_cd"] = {"stopped": stopped, "telemetry": mid, "pwm": brake_pwm()}
    if not stopped:
        emergency_apply("NO_STOP_BETWEEN_CD", result)
    if brake_pwm().get("servo5_raw_us") != 2000 or brake_pwm().get("servo6_raw_us") != 2000:
        emergency_apply(f"BRAKES_LOST_BEFORE_D:{brake_pwm()}", result)

    # Motor D
    d = motor_test("D", result)
    result["motor_D"] = d
    print(
        "MOTOR_D",
        "peak",
        d["peak"],
        "stopped",
        d["stopped"],
        "status",
        d.get("status_last"),
        flush=True,
    )
    if not d["stopped"]:
        emergency_apply("NO_STOP_AFTER_D", result)
    if not d.get("status_last", {}).get("ok"):
        emergency_apply(f"MOTOR_D_TX_FAIL:{d.get('status_last')}", result)

    final = restore_protected(result)
    print("FINAL", json.dumps(final, ensure_ascii=False), flush=True)
    ok = (
        final.get("pwm", {}).get("servo5_raw_us") == 999
        and final.get("pwm", {}).get("servo6_raw_us") == 999
        and (final.get("armed") or {}).get("value") == "DISARMED"
        and final.get("sole") is True
        and final.get("stop_latch") is True
        and "--brake-hold-only" in (final.get("cmdline") or "")
    )
    result["ok"] = bool(ok)
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if not ok:
        raise SystemExit(f"RESTORE_UNEXPECTED:{final}")
    print("OK", flush=True)


if __name__ == "__main__":
    main()
