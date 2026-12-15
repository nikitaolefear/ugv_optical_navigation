#!/usr/bin/env python3
"""Controlled SERVICE MT: free-spin gate → RELEASE → C 5% → D 5% → APPLY.

Stall: rising motor current without RPM → stop, no throttle raise.
Duty abort 0.08. Duration ≤5 s. No VESC change. STOP preserved.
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
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/controlled-mt-cd.json")
DUTY_ABORT = 0.08
RPM_SPIN_MIN = 30.0
STALL_I_MOTOR = 3.0
STALL_RPM_MAX = 5.0
STALL_AFTER_S = 0.4
THROTTLE = 5.0
DURATION = 5.0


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
    raise SystemExit(f"MT_BLOCKED: {msg}")


def wheels():
    tel = http("/api/service/telemetry")
    return {
        "armed": tel.get("armed"),
        "brake_pwm": tel.get("brake_pwm"),
        "left": tel.get("left"),
        "right": tel.get("right"),
    }


def side_for(motor: str, snap: dict) -> dict:
    return snap.get("left" if motor == "C" else "right") or {}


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


def journal_since(offset: int) -> list:
    if not JOURNAL.is_file():
        return []
    raw = JOURNAL.read_bytes()
    if len(raw) <= offset:
        return []
    rows = []
    for line in raw[offset:].decode("utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            rows.append({"raw": line})
    return rows


def peak(samples, motor: str) -> dict:
    rpms, duties, im, ib, faults = [], [], [], [], []
    armed_true = 0
    for s in samples:
        w = side_for(motor, s)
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
        if (s.get("armed") or {}).get("value") == "ARMED":
            armed_true += 1
    return {
        "rpm_abs_max": max((abs(x) for x in rpms), default=0.0),
        "duty_abs_max": max((abs(x) for x in duties), default=0.0),
        "motor_current_abs_max": max((abs(x) for x in im), default=0.0),
        "battery_current_abs_max": max((abs(x) for x in ib), default=0.0),
        "fault_codes": sorted(set(faults)),
        "armed_samples": armed_true,
        "n": len(samples),
    }


def sample_during(motor: str, duration: float, period: float = 0.15) -> list:
    samples = []
    t0 = time.monotonic()
    deadline = t0 + duration
    while True:
        snap = {"t": time.time(), **wheels()}
        samples.append(snap)
        w = side_for(motor, snap)
        d = w.get("duty")
        if isinstance(d, (int, float)) and abs(d) > DUTY_ABORT:
            snap["duty_abort"] = True
            return samples
        elapsed = time.monotonic() - t0
        rpm = abs(float(w.get("rpm") or 0))
        im = abs(float(w.get("motor_current_a") or 0))
        if elapsed >= STALL_AFTER_S and im >= STALL_I_MOTOR and rpm < STALL_RPM_MAX:
            snap["stall_abort"] = True
            return samples
        if time.monotonic() >= deadline:
            break
        time.sleep(period)
    return samples


def restore(log: dict) -> None:
    try:
        if not http("/api/service/status").get("service_mode"):
            http(
                "/api/service/enter",
                body={"actor_id": 44, "actor": "day44-controlled-mt-restore"},
            )
    except Exception as exc:
        log["restore_enter_error"] = f"{type(exc).__name__}:{exc}"
    try:
        log["apply"] = http("/api/bench/brakes/apply", body={})
        log["apply_pwm"] = wait_pwm(False)
    except Exception as exc:
        log["apply_error"] = f"{type(exc).__name__}:{exc}"
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass
    try:
        log["exit"] = http(
            "/api/service/exit",
            body={"actor_id": 44, "actor": "day44-controlled-mt"},
        )
    except Exception as exc:
        log["exit_error"] = f"{type(exc).__name__}:{exc}"
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass


def free_spin_gate(wait_s: float) -> dict:
    tel = wheels()
    left, right = tel.get("left") or {}, tel.get("right") or {}
    if (tel.get("armed") or {}).get("value") != "DISARMED":
        blocked("not DISARMED before free-spin")
    if abs(float(left.get("motor_current_a") or 0)) > 0 or abs(
        float(right.get("motor_current_a") or 0)
    ) > 0:
        blocked("motor current not zero before free-spin")
    enter = http(
        "/api/service/enter",
        body={"actor_id": 44, "actor": "day44-controlled-mt"},
    )
    if enter.get("ok") is not True and enter.get("state") != "ENTERED":
        blocked(f"enter failed: {enter}")
    rel = http("/api/bench/brakes/release", body={})
    pwm = wait_pwm(True)
    print("FREE_SPIN_WINDOW", pwm, flush=True)
    hits = []
    t0 = time.time()
    while time.time() - t0 < wait_s:
        w = wheels()
        if (w.get("armed") or {}).get("value") != "DISARMED":
            blocked("armed during free-spin window")
        L, R = w.get("left") or {}, w.get("right") or {}
        if abs(float(L.get("duty") or 0)) > 0.01 or abs(float(R.get("duty") or 0)) > 0.01:
            blocked("duty appeared during free-spin")
        if abs(float(L.get("rpm") or 0)) >= 5.0 or abs(float(R.get("rpm") or 0)) >= 5.0:
            hits.append(
                {
                    "t": time.time(),
                    "L_rpm": L.get("rpm"),
                    "R_rpm": R.get("rpm"),
                }
            )
            print("HAND_RPM", hits[-1], flush=True)
            break
        time.sleep(0.25)
    return {
        "enter": enter,
        "release": rel,
        "release_pwm": pwm,
        "hand_rpm_hits": hits,
        "pass": bool(hits),
        "operator_admission": True,
    }


def run_step(motor: str) -> dict:
    before = wheels()
    j0 = JOURNAL.stat().st_size if JOURNAL.is_file() else 0
    reply = http(
        "/api/bench/motor-test",
        body={
            "motor": motor,
            "throttle_pct": THROTTLE,
            "duration_s": DURATION,
            "use_pwm": False,
        },
    )
    if reply.get("ok") is not True:
        blocked(f"MT rejected {motor}: {reply}")
    print(f"+ MT {motor} {THROTTLE}% / {DURATION}s", flush=True)
    samples = sample_during(motor, DURATION + 0.5)
    time.sleep(0.5)
    settled = wheels()
    time.sleep(0.4)
    settled2 = wheels()
    jd = journal_since(j0)
    pk = peak(samples, motor)
    texts = [r for r in jd if r.get("kind") == "STATUSTEXT"]
    arms = [r for r in jd if r.get("kind") == "ARM_STATE"]
    acks = [r for r in jd if r.get("kind") == "COMMAND_ACK"]
    stall = any(s.get("stall_abort") for s in samples)
    duty_ab = any(s.get("duty_abort") for s in samples)
    spin = pk["rpm_abs_max"] >= RPM_SPIN_MIN
    stopped = abs(float(side_for(motor, settled2).get("rpm") or 0)) < 1.0 and abs(
        float(side_for(motor, settled2).get("duty") or 0)
    ) < 0.005
    step = {
        "motor": motor,
        "throttle_pct": THROTTLE,
        "duration_s": DURATION,
        "request": reply,
        "before": before,
        "samples": samples,
        "settled": settled2,
        "peaks": pk,
        "command_acks": acks,
        "arm_states": arms[-16:],
        "statustext": texts,
        "stall_abort": stall,
        "duty_abort_triggered": duty_ab,
        "spin_confirmed": spin,
        "stopped": stopped,
        "journal_kind_counts": {
            k: sum(1 for r in jd if r.get("kind") == k)
            for k in sorted({r.get("kind") for r in jd})
        },
    }
    print(
        f"  rpm={pk['rpm_abs_max']} duty={pk['duty_abs_max']} "
        f"Im={pk['motor_current_abs_max']} Ib={pk['battery_current_abs_max']} "
        f"spin={spin} stall={stall} duty_abort={duty_ab} stopped={stopped} "
        f"acks={len(acks)} texts={[t.get('text') for t in texts]}",
        flush=True,
    )
    return step


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--i-have-live-admission", action="store_true", required=True)
    ap.add_argument("--motors-reconnected", action="store_true", required=True)
    ap.add_argument("--platform-secured", action="store_true", required=True)
    ap.add_argument("--stop-in-hand", action="store_true", required=True)
    ap.add_argument("--free-spin-confirmed", action="store_true", required=True)
    ap.add_argument("--free-spin-wait-s", type=float, default=35.0)
    args = ap.parse_args()

    if not INHIBIT.is_file():
        blocked("inhibit missing")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked(f"STOP/movement: {stop}")
    svc = http("/api/service/status")
    lim = svc.get("limits") or {}
    if float(lim.get("duty_abort", 1)) > DUTY_ABORT + 1e-9:
        blocked(f"duty_abort weakened: {lim}")
    if float(lim.get("duty_abort", 0)) + 1e-9 < DUTY_ABORT:
        # Owner stricter than runner — OK; align runner expectation
        pass
    if abs(float(lim.get("duty_abort", 0)) - DUTY_ABORT) > 1e-6:
        blocked(f"duty_abort mismatch: {lim}")
    if float(lim.get("duration_s_max", 0)) < DURATION:
        blocked(f"duration limit: {lim}")

    log = {
        "base_commit": "8656048",
        "stand": {
            "limits": lim,
            "inhibit": True,
            "stop_latch": True,
            "movement_allowed": False,
            "free_spin_operator_flag": True,
            "vesc_before": wheels(),
        },
        "results": [],
    }

    try:
        fs = free_spin_gate(args.free_spin_wait_s)
        log["free_spin"] = fs
        if not fs["pass"] and not args.free_spin_confirmed:
            blocked("free-spin RPM not seen")
        if not fs["pass"]:
            log["free_spin"]["pass_via_operator_admission"] = True
            print("FREE_SPIN_OPERATOR_ADMISSION (no hand RPM in window)", flush=True)

        # RELEASE already held from free-spin gate
        pwm = wheels().get("brake_pwm") or {}
        if pwm.get("servo5_raw_us") != 2000 or pwm.get("servo6_raw_us") != 2000:
            http("/api/bench/brakes/release", body={})
            log["release_pwm"] = wait_pwm(True)
        else:
            log["release_pwm"] = {
                "servo5_raw_us": 2000,
                "servo6_raw_us": 2000,
                "brake_command": pwm.get("brake_command"),
            }
        print("RELEASE_OK", log["release_pwm"], flush=True)

        for motor in ("C", "D"):
            step = run_step(motor)
            log["results"].append(step)
            if step["duty_abort_triggered"]:
                log["state"] = "DUTY_ABORT_STOP"
                log["stop_motor"] = motor
                restore(log)
                OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
                print(json.dumps({"summary": log["state"], "motor": motor}, indent=2))
                return 2
            if step["stall_abort"] or (
                step["peaks"]["motor_current_abs_max"] >= STALL_I_MOTOR
                and not step["spin_confirmed"]
            ):
                log["state"] = "STALL_STOP"
                log["stop_motor"] = motor
                restore(log)
                OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
                print(
                    json.dumps(
                        {
                            "summary": log["state"],
                            "motor": motor,
                            "peaks": step["peaks"],
                        },
                        indent=2,
                        default=str,
                    )
                )
                return 3
            if not step["spin_confirmed"]:
                log["state"] = "NO_SPIN_STOP"
                log["stop_motor"] = motor
                restore(log)
                OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
                print(json.dumps({"summary": log["state"], "motor": motor, "peaks": step["peaks"]}, indent=2, default=str))
                return 4
            if not step["stopped"]:
                time.sleep(1.0)
                step["settled_retry"] = wheels()
                step["stopped"] = abs(
                    float(side_for(motor, step["settled_retry"]).get("rpm") or 0)
                ) < 1.0

        restore(log)
        final = http("/api/service/status")
        log["final"] = final
        log["final_wheels"] = wheels()
        if final.get("service_mode") is not False:
            blocked("SERVICE still active")
        log["state"] = "CONTROLLED_MT_PASS"
    except Exception:
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass
        raise

    OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "summary": log["state"],
                "release_pwm": log.get("release_pwm"),
                "apply_pwm": log.get("apply_pwm"),
                "results": [
                    {
                        "motor": r["motor"],
                        "spin": r["spin_confirmed"],
                        "stopped": r["stopped"],
                        "peaks": r["peaks"],
                        "acks": len(r.get("command_acks") or []),
                        "stall": r["stall_abort"],
                    }
                    for r in log["results"]
                ],
                "out": str(OUT),
            },
            indent=2,
            default=str,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
