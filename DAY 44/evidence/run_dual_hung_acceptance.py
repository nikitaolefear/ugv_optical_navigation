#!/usr/bin/env python3
"""Dual hung acceptance: overlapping C+D MT, normal stop, optional E-STOP.

Second DO_MOTOR_TEST must not cancel the first (both RPM in same samples).
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

PORT = 8084
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/dual-hung-acceptance.json")
DUTY_ABORT = 0.08
RPM_SPIN_MIN = 30.0
STALL_I = 3.0
STALL_RPM = 5.0
STALL_AFTER = 1.5
STALL_STREAK = 3


def http(path, *, body=None):
    data = None
    headers = {}
    method = "GET"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
        method = "POST"
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}", data=data, headers=headers, method=method
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.load(resp)


def blocked(msg: str) -> None:
    raise SystemExit(f"DUAL_BLOCKED: {msg}")


def wheels():
    tel = http("/api/service/telemetry")
    return {
        "armed": tel.get("armed"),
        "brake_pwm": tel.get("brake_pwm"),
        "left": tel.get("left"),
        "right": tel.get("right"),
    }


def wait_pwm(release: bool, seconds=30):
    want = (2000, 2000) if release else (999, 999)
    deadline = time.monotonic() + seconds
    last = None
    last_assert = 0.0
    while time.monotonic() < deadline:
        pwm = wheels().get("brake_pwm") or {}
        last = (pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us"), pwm.get("brake_command"))
        if (
            pwm.get("servo5_raw_us") == want[0]
            and pwm.get("servo6_raw_us") == want[1]
            and pwm.get("servo_state") == "FRESH"
        ):
            return {
                "servo5_raw_us": want[0],
                "servo6_raw_us": want[1],
                "brake_command": pwm.get("brake_command"),
            }
        now = time.monotonic()
        if now - last_assert >= 2.0:
            try:
                if release:
                    http("/api/bench/brakes/release", body={})
                else:
                    http("/api/bench/brakes/apply", body={})
            except Exception:
                pass
            last_assert = now
        time.sleep(0.25)
    blocked(f"PWM not {want}: {last}")


def wait_pending_clear(timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not http("/api/bench/motor-test/status").get("pending"):
            return True
        time.sleep(0.05)
    return False


def restore(log: dict) -> None:
    try:
        if not http("/api/service/status").get("service_mode"):
            http("/api/service/enter", body={"actor_id": 44, "actor": "day44-dual-restore"})
    except Exception as exc:
        log["restore_enter_error"] = str(exc)
    try:
        log["apply"] = http("/api/bench/brakes/apply", body={})
        log["apply_pwm"] = wait_pwm(False)
    except Exception as exc:
        log["apply_error"] = str(exc)
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass
    try:
        if http("/api/service/status").get("service_mode"):
            log["exit"] = http(
                "/api/service/exit", body={"actor_id": 44, "actor": "day44-dual-accept"}
            )
    except Exception as exc:
        log["exit_error"] = str(exc)


def sample_dual(duration: float, period: float = 0.12, *, until_estop_check=None) -> list:
    samples = []
    t0 = time.monotonic()
    streak = 0
    while True:
        snap = {"t": time.time(), **wheels()}
        samples.append(snap)
        if until_estop_check is not None and until_estop_check(snap, time.monotonic() - t0):
            snap["estop_trigger_point"] = True
            return samples
        for side in ("left", "right"):
            d = (snap.get(side) or {}).get("duty")
            if isinstance(d, (int, float)) and abs(d) > DUTY_ABORT:
                snap["duty_abort"] = True
                return samples
        elapsed = time.monotonic() - t0
        L, R = snap.get("left") or {}, snap.get("right") or {}
        rpm_l = abs(float(L.get("rpm") or 0))
        rpm_r = abs(float(R.get("rpm") or 0))
        im_l = abs(float(L.get("motor_current_a") or 0))
        im_r = abs(float(R.get("motor_current_a") or 0))
        if rpm_l >= RPM_SPIN_MIN or rpm_r >= RPM_SPIN_MIN:
            streak = 0
        elif elapsed >= STALL_AFTER and (
            (im_l >= STALL_I and rpm_l < STALL_RPM) or (im_r >= STALL_I and rpm_r < STALL_RPM)
        ):
            streak += 1
            if streak >= STALL_STREAK:
                snap["stall_abort"] = True
                return samples
        else:
            streak = 0
        if elapsed >= duration:
            break
        time.sleep(period)
    return samples


def analyze(samples: list) -> dict:
    def side(name: str) -> dict:
        rpms, duties, im, ib, faults = [], [], [], [], []
        for s in samples:
            w = s.get(name) or {}
            if isinstance(w.get("rpm"), (int, float)):
                rpms.append(float(w["rpm"]))
            if isinstance(w.get("duty"), (int, float)):
                duties.append(float(w["duty"]))
            if isinstance(w.get("motor_current_a"), (int, float)):
                im.append(float(w["motor_current_a"]))
            if isinstance(w.get("battery_current_a"), (int, float)):
                ib.append(float(w["battery_current_a"]))
            if w.get("fault_code") is not None:
                faults.append(w.get("fault_code"))
        return {
            "rpm_signed_min": min(rpms) if rpms else None,
            "rpm_signed_max": max(rpms) if rpms else None,
            "rpm_abs_max": max((abs(x) for x in rpms), default=0.0),
            "duty_abs_max": max((abs(x) for x in duties), default=0.0),
            "motor_current_abs_max": max((abs(x) for x in im), default=0.0),
            "battery_current_abs_max": max((abs(x) for x in ib), default=0.0),
            "fault_codes": sorted(set(faults)),
        }

    left, right = side("left"), side("right")
    overlap_n = 0
    for s in samples:
        L, R = s.get("left") or {}, s.get("right") or {}
        if abs(float(L.get("rpm") or 0)) >= RPM_SPIN_MIN and abs(float(R.get("rpm") or 0)) >= RPM_SPIN_MIN:
            overlap_n += 1
    same_sign = False
    if left["rpm_signed_max"] is not None and right["rpm_signed_max"] is not None:
        # both predominantly positive or both negative at peaks
        same_sign = (left["rpm_signed_max"] > 0 and right["rpm_signed_max"] > 0) or (
            (left["rpm_signed_min"] or 0) < 0 and (right["rpm_signed_min"] or 0) < 0
        )
    return {
        "left": left,
        "right": right,
        "both_spin": left["rpm_abs_max"] >= RPM_SPIN_MIN and right["rpm_abs_max"] >= RPM_SPIN_MIN,
        "overlap_samples_both_spinning": overlap_n,
        "second_did_not_cancel_first": overlap_n >= 2,
        "same_sign_rpm": same_sign,
        "rpm_ratio_R_over_L": (
            round(right["rpm_abs_max"] / left["rpm_abs_max"], 4) if left["rpm_abs_max"] else None
        ),
        "rpm_delta_R_minus_L": round(right["rpm_abs_max"] - left["rpm_abs_max"], 3),
    }


def tx_dual(throttle: float, duration: float) -> dict:
    r_c = http(
        "/api/bench/motor-test",
        body={"motor": "C", "throttle_pct": throttle, "duration_s": duration, "use_pwm": False},
    )
    if r_c.get("ok") is not True:
        blocked(f"C rejected: {r_c}")
    if not wait_pending_clear():
        blocked("pending C not cleared")
    r_d = http(
        "/api/bench/motor-test",
        body={"motor": "D", "throttle_pct": throttle, "duration_s": duration, "use_pwm": False},
    )
    if r_d.get("ok") is not True:
        blocked(f"D rejected: {r_d}")
    return {"C": r_c, "D": r_d}


def ensure_service_release(log: dict) -> None:
    svc = http("/api/service/status")
    if svc.get("service_mode") is not True:
        enter = http("/api/service/enter", body={"actor_id": 44, "actor": "day44-dual-accept"})
        log.setdefault("reenters", []).append(enter)
        if enter.get("ok") is not True and enter.get("state") != "ENTERED":
            blocked(f"enter failed: {enter}")
    http("/api/bench/brakes/release", body={})
    log["release_pwm"] = wait_pwm(True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--i-have-live-admission", action="store_true", required=True)
    ap.add_argument("--motors-reconnected", action="store_true", required=True)
    ap.add_argument("--platform-secured", action="store_true", required=True)
    ap.add_argument("--wheels-hung", action="store_true", required=True)
    ap.add_argument("--stop-in-hand", action="store_true", required=True)
    ap.add_argument("--free-spin-pass-operator", action="store_true", required=True)
    ap.add_argument("--release-physically-confirmed", action="store_true", required=True)
    ap.add_argument("--forward-direction-confirmed", action="store_true", required=True)
    ap.add_argument("--throttle-pct", type=float, default=5.0)
    ap.add_argument("--duration-s", type=float, default=3.0)
    args = ap.parse_args()

    if not INHIBIT.is_file():
        blocked("inhibit missing")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked(f"STOP/movement: {stop}")
    lim = http("/api/service/status").get("limits") or {}
    if abs(float(lim.get("duty_abort", 0)) - DUTY_ABORT) > 1e-6:
        blocked(f"duty_abort mismatch: {lim}")

    log = {
        "base_commit": "438e38f",
        "limits": lim,
        "admissions": {
            "live": True,
            "wheels_hung": True,
            "release_physical": True,
            "forward_direction_operator": True,
            "free_spin_pass": True,
        },
        "phases": {},
    }

    try:
        ensure_service_release(log)
        print("RELEASE", log.get("release_pwm"), flush=True)

        # Phase A: normal dual + natural stop
        print("PHASE_A_NORMAL_DUAL", flush=True)
        tx = tx_dual(args.throttle_pct, args.duration_s)
        samples = sample_dual(args.duration_s + 0.8)
        time.sleep(0.7)
        settled = wheels()
        pk = analyze(samples)
        phase_a = {
            "tx": tx,
            "peaks": pk,
            "samples_n": len(samples),
            "duty_abort": any(s.get("duty_abort") for s in samples),
            "stall_abort": any(s.get("stall_abort") for s in samples),
            "stopped": abs(float((settled.get("left") or {}).get("rpm") or 0)) < 1.0
            and abs(float((settled.get("right") or {}).get("rpm") or 0)) < 1.0,
            "settled": {
                "left": {k: (settled.get("left") or {}).get(k) for k in ("rpm", "duty", "motor_current_a", "fault_code")},
                "right": {k: (settled.get("right") or {}).get(k) for k in ("rpm", "duty", "motor_current_a", "fault_code")},
            },
            "samples": samples,
        }
        log["phases"]["A_normal"] = phase_a
        print(
            json.dumps(
                {
                    "A": {
                        "overlap": pk["overlap_samples_both_spinning"],
                        "no_cancel": pk["second_did_not_cancel_first"],
                        "both_spin": pk["both_spin"],
                        "same_sign": pk["same_sign_rpm"],
                        "ratio": pk["rpm_ratio_R_over_L"],
                        "delta": pk["rpm_delta_R_minus_L"],
                        "L": pk["left"],
                        "R": pk["right"],
                        "stopped": phase_a["stopped"],
                        "stall": phase_a["stall_abort"],
                        "duty_abort": phase_a["duty_abort"],
                    }
                },
                indent=2,
                default=str,
            ),
            flush=True,
        )
        if phase_a["duty_abort"] or phase_a["stall_abort"] or not pk["both_spin"]:
            log["state"] = "PHASE_A_FAIL"
            return 2
        if not pk["second_did_not_cancel_first"]:
            log["state"] = "OVERLAP_FAIL_SECOND_CANCELLED_FIRST"
            return 3
        if not phase_a["stopped"]:
            log["state"] = "PHASE_A_NO_STOP"
            return 4

        # settle before E-STOP phase
        time.sleep(1.5)
        ensure_service_release(log)

        # Phase B: emergency STOP while spinning
        print("PHASE_B_ESTOP", flush=True)
        tx_b = tx_dual(args.throttle_pct, min(5.0, max(args.duration_s, 3.0)))

        def trigger(snap, elapsed):
            L, R = snap.get("left") or {}, snap.get("right") or {}
            return elapsed >= 0.6 and (
                abs(float(L.get("rpm") or 0)) >= RPM_SPIN_MIN
                or abs(float(R.get("rpm") or 0)) >= RPM_SPIN_MIN
            )

        samples_b = sample_dual(5.0, until_estop_check=trigger)
        estop = http("/api/service/stop", body={"emergency": True})
        # watch stop settle
        post = []
        for _ in range(20):
            post.append({"t": time.time(), **wheels(), "svc": http("/api/service/status")})
            time.sleep(0.15)
        pk_b = analyze(samples_b)
        last = post[-1] if post else wheels()
        phase_b = {
            "tx": tx_b,
            "estop": estop,
            "peaks_before_estop": pk_b,
            "samples_before_estop": samples_b,
            "post_samples": post,
            "service_after": (last.get("svc") or {}).get("service_mode")
            if isinstance(last, dict)
            else None,
            "last_stop_reason": (last.get("svc") or {}).get("last_stop_reason")
            if isinstance(last, dict)
            else None,
            "rpm_after": {
                "left": (last.get("left") or {}).get("rpm"),
                "right": (last.get("right") or {}).get("rpm"),
            },
            "brake_after": {
                k: (last.get("brake_pwm") or {}).get(k)
                for k in ("brake_command", "servo5_raw_us", "servo6_raw_us")
            },
            "estop_stopped": abs(float((last.get("left") or {}).get("rpm") or 0)) < 1.0
            and abs(float((last.get("right") or {}).get("rpm") or 0)) < 1.0,
        }
        log["phases"]["B_estop"] = phase_b
        print(
            json.dumps(
                {
                    "B": {
                        "spin_before": pk_b["both_spin"] or pk_b["left"]["rpm_abs_max"] > 0,
                        "estop_stopped": phase_b["estop_stopped"],
                        "service_after": phase_b["service_after"],
                        "stop_reason": phase_b["last_stop_reason"],
                        "brake_after": phase_b["brake_after"],
                        "rpm_after": phase_b["rpm_after"],
                    }
                },
                indent=2,
                default=str,
            ),
            flush=True,
        )
        if not phase_b["estop_stopped"]:
            log["state"] = "ESTOP_FAIL"
            return 5

        log["state"] = "DUAL_HUNG_ACCEPTANCE_PASS"
        log["forward_direction"] = {
            "operator_confirmed": True,
            "telemetry_same_sign": pk["same_sign_rpm"],
            "C_rpm_peak_signed": pk["left"]["rpm_signed_max"],
            "D_rpm_peak_signed": pk["right"]["rpm_signed_max"],
        }
        log["rpm_mismatch_observed"] = {
            "ratio_R_over_L": pk["rpm_ratio_R_over_L"],
            "delta_R_minus_L": pk["rpm_delta_R_minus_L"],
            "compensated": False,
        }
    finally:
        restore(log)
        final = {
            "service": http("/api/service/status").get("service_mode"),
            "armed": http("/api/service/telemetry").get("armed"),
            "brake": {
                k: (http("/api/service/telemetry").get("brake_pwm") or {}).get(k)
                for k in ("brake_command", "servo5_raw_us", "servo6_raw_us")
            },
            "stop": http("/api/production-stop").get("stop_latch"),
            "movement": http("/api/production-stop").get("movement_allowed"),
        }
        log["protected"] = final
        OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
        print(
            json.dumps(
                {"summary": log.get("state"), "protected": final, "out": str(OUT)},
                indent=2,
                default=str,
            ),
            flush=True,
        )
    return 0 if log.get("state") == "DUAL_HUNG_ACCEPTANCE_PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
