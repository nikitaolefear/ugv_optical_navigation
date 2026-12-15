#!/usr/bin/env python3
"""Prepare / optionally run dual hung C+D overlap MT for straight-path prep.

Does NOT run unless all admission flags are set.
Does not change VESC or autonomous Lua DUTY_LIMIT.
Physical ground outing requires a separate later admission.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

PORT = 8084
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/motor-test-journal.jsonl")
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/dual-hung-mt.json")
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


def wait_pwm(release: bool, seconds=20):
    want = (2000, 2000) if release else (999, 999)
    deadline = time.monotonic() + seconds
    last = None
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
        time.sleep(0.25)
    blocked(f"PWM not {want}: {last}")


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
        log["exit"] = http(
            "/api/service/exit", body={"actor_id": 44, "actor": "day44-dual-hung"}
        )
    except Exception as exc:
        log["exit_error"] = str(exc)


def wait_pending_clear(timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        st = http("/api/bench/motor-test/status")
        if not st.get("pending"):
            return True
        time.sleep(0.05)
    return False


def sample_dual(duration: float, period: float = 0.15) -> list:
    samples = []
    t0 = time.monotonic()
    streak = 0
    while True:
        snap = {"t": time.time(), **wheels()}
        samples.append(snap)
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
        if time.monotonic() - t0 >= duration:
            break
        time.sleep(period)
    return samples


def peaks(samples: list) -> dict:
    def side_peak(side: str) -> dict:
        rpms, duties, im, ib = [], [], [], []
        for s in samples:
            w = s.get(side) or {}
            if isinstance(w.get("rpm"), (int, float)):
                rpms.append(float(w["rpm"]))
            if isinstance(w.get("duty"), (int, float)):
                duties.append(float(w["duty"]))
            if isinstance(w.get("motor_current_a"), (int, float)):
                im.append(float(w["motor_current_a"]))
            if isinstance(w.get("battery_current_a"), (int, float)):
                ib.append(float(w["battery_current_a"]))
        return {
            "rpm_signed_min": min(rpms) if rpms else None,
            "rpm_signed_max": max(rpms) if rpms else None,
            "rpm_abs_max": max((abs(x) for x in rpms), default=0.0),
            "duty_abs_max": max((abs(x) for x in duties), default=0.0),
            "motor_current_abs_max": max((abs(x) for x in im), default=0.0),
            "battery_current_abs_max": max((abs(x) for x in ib), default=0.0),
        }

    left, right = side_peak("left"), side_peak("right")
    return {
        "left": left,
        "right": right,
        "both_spin": left["rpm_abs_max"] >= RPM_SPIN_MIN
        and right["rpm_abs_max"] >= RPM_SPIN_MIN,
        "same_sign": (
            left["rpm_signed_max"] is not None
            and right["rpm_signed_max"] is not None
            and (
                (left["rpm_signed_max"] >= 0 and right["rpm_signed_max"] >= 0)
                or (left["rpm_signed_min"] is not None and right["rpm_signed_min"] is not None
                    and left["rpm_signed_min"] <= 0 and right["rpm_signed_min"] <= 0)
            )
        ),
        "rpm_ratio_R_over_L": (
            round(right["rpm_abs_max"] / left["rpm_abs_max"], 4)
            if left["rpm_abs_max"]
            else None
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--prepare-only", action="store_true", help="Write plan JSON, no motion")
    ap.add_argument("--i-have-live-admission", action="store_true")
    ap.add_argument("--motors-reconnected", action="store_true")
    ap.add_argument("--platform-secured", action="store_true")
    ap.add_argument("--wheels-hung", action="store_true")
    ap.add_argument("--stop-in-hand", action="store_true")
    ap.add_argument("--free-spin-pass-operator", action="store_true")
    ap.add_argument("--throttle-pct", type=float, default=5.0)
    ap.add_argument("--duration-s", type=float, default=3.0)
    ap.add_argument("--stop-test", action="store_true", help="Also verify normal end-stop; GPIO remains available")
    args = ap.parse_args()

    plan = {
        "base_commit": "3057cc7",
        "path": "SERVICE+RELEASE + overlapping DO_MOTOR_TEST C(inst3) then D(inst4)",
        "solo_mismatch_ref": "straight-prep-rpm-mismatch.json",
        "stages": [
            "1 hung dual rotate both",
            "2 confirm same direction (signed RPM)",
            "3 normal stop after duration + emergency STOP capability",
            "4 short straight outing — separate admission later",
        ],
        "service_limits": http("/api/service/status").get("limits")
        if not args.prepare_only
        else {"duty_abort": 0.08, "throttle_pct_max": 27.0, "duration_s_max": 5.0},
        "autonomous_lua_duty_limit": 0.02,
        "physical_run": False,
    }

    if args.prepare_only:
        Path("/home/ugvs2/.local/state/ugv-hmi/dual-hung-prep.json").write_text(
            json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        # also local-friendly print
        print(json.dumps({"summary": "PREP_ONLY", **plan}, indent=2, ensure_ascii=False))
        return 0

    for flag, name in (
        (args.i_have_live_admission, "live admission"),
        (args.motors_reconnected, "motors reconnected"),
        (args.platform_secured, "platform secured"),
        (args.wheels_hung, "wheels hung"),
        (args.stop_in_hand, "stop in hand"),
        (args.free_spin_pass_operator, "free-spin pass"),
    ):
        if not flag:
            blocked(f"missing {name}")

    if not INHIBIT.is_file():
        blocked("inhibit missing")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked(f"STOP/movement: {stop}")
    lim = (http("/api/service/status").get("limits") or {})
    if abs(float(lim.get("duty_abort", 0)) - DUTY_ABORT) > 1e-6:
        blocked(f"duty_abort mismatch {lim}")
    if not (0 < args.throttle_pct <= float(lim.get("throttle_pct_max", 0))):
        blocked("throttle out of service limit")
    if not (0 < args.duration_s <= float(lim.get("duration_s_max", 0))):
        blocked("duration out of service limit")

    log = {"plan": plan, "throttle_pct": args.throttle_pct, "duration_s": args.duration_s}
    try:
        enter = http(
            "/api/service/enter", body={"actor_id": 44, "actor": "day44-dual-hung"}
        )
        if enter.get("ok") is not True and enter.get("state") != "ENTERED":
            blocked(f"enter: {enter}")
        log["enter"] = enter
        http("/api/bench/brakes/release", body={})
        log["release_pwm"] = wait_pwm(True)

        # Overlap: TX C, clear pending, TX D, sample both
        j0 = JOURNAL.stat().st_size if JOURNAL.is_file() else 0
        r_c = http(
            "/api/bench/motor-test",
            body={
                "motor": "C",
                "throttle_pct": args.throttle_pct,
                "duration_s": args.duration_s,
                "use_pwm": False,
            },
        )
        if r_c.get("ok") is not True:
            blocked(f"C rejected: {r_c}")
        if not wait_pending_clear():
            blocked("pending C not cleared")
        r_d = http(
            "/api/bench/motor-test",
            body={
                "motor": "D",
                "throttle_pct": args.throttle_pct,
                "duration_s": args.duration_s,
                "use_pwm": False,
            },
        )
        if r_d.get("ok") is not True:
            blocked(f"D rejected: {r_d}")
        log["tx"] = {"C": r_c, "D": r_d}
        print("DUAL_TX", args.throttle_pct, args.duration_s, flush=True)
        samples = sample_dual(args.duration_s + 0.8)
        time.sleep(0.6)
        settled = wheels()
        pk = peaks(samples)
        log["samples"] = samples
        log["peaks"] = pk
        log["settled"] = settled
        log["duty_abort"] = any(s.get("duty_abort") for s in samples)
        log["stall_abort"] = any(s.get("stall_abort") for s in samples)
        log["stopped"] = abs(float((settled.get("left") or {}).get("rpm") or 0)) < 1.0 and abs(
            float((settled.get("right") or {}).get("rpm") or 0)
        ) < 1.0
        log["journal_offset"] = j0
        if log["duty_abort"]:
            log["state"] = "DUTY_ABORT_STOP"
        elif log["stall_abort"]:
            log["state"] = "STALL_STOP"
        elif not pk["both_spin"]:
            log["state"] = "NO_DUAL_SPIN"
        elif not log["stopped"]:
            log["state"] = "SPIN_BUT_NOT_STOPPED"
        else:
            log["state"] = "DUAL_HUNG_PASS"
            if args.stop_test:
                log["normal_stop_ok"] = True
        print(
            json.dumps(
                {
                    "summary": log["state"],
                    "peaks": pk,
                    "stopped": log["stopped"],
                    "stall": log["stall_abort"],
                    "duty_abort": log["duty_abort"],
                },
                indent=2,
                default=str,
            ),
            flush=True,
        )
    finally:
        restore(log)
        OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
        print("OUT", OUT, "apply", log.get("apply_pwm"), flush=True)
    return 0 if log.get("state") == "DUAL_HUNG_PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
