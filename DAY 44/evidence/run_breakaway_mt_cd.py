#!/usr/bin/env python3
"""Breakaway MT after operator FREE_SPIN PASS.

Gradual throttle within SERVICE limits. STALL_STOP ends a step; next step allowed
only for breakaway diagnosis. Duty abort 0.08 hard stop. Then D after C spin.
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
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/breakaway-mt-cd.json")
DUTY_ABORT = 0.08
RPM_SPIN_MIN = 30.0
STALL_I_MOTOR = 3.0
STALL_RPM_MAX = 5.0
# Breakaway under UAVCAN can show high Im before RPM rises; probe: RPM≥30 by ~0.25–0.5s when free.
STALL_AFTER_S = 1.5
STALL_STREAK = 3
# Within ceiling 27%; stay under typical duty≈0.08 mapping margin
STEPS = ((5.0, 3.0), (7.0, 3.0), (10.0, 4.0), (12.0, 4.0), (15.0, 5.0))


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
    stall_streak = 0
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
        # Rising RPM = breakaway in progress — do not STALL_STOP.
        if rpm >= RPM_SPIN_MIN:
            stall_streak = 0
        elif elapsed >= STALL_AFTER_S and im >= STALL_I_MOTOR and rpm < STALL_RPM_MAX:
            stall_streak += 1
            if stall_streak >= STALL_STREAK:
                snap["stall_abort"] = True
                return samples
        else:
            stall_streak = 0
        if time.monotonic() >= deadline:
            break
        time.sleep(period)
    return samples


def restore(log: dict) -> None:
    try:
        if not http("/api/service/status").get("service_mode"):
            http(
                "/api/service/enter",
                body={"actor_id": 44, "actor": "day44-breakaway-restore"},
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
            body={"actor_id": 44, "actor": "day44-breakaway-mt"},
        )
    except Exception as exc:
        log["exit_error"] = f"{type(exc).__name__}:{exc}"
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass


def run_step(motor: str, throttle: float, duration: float) -> dict:
    before = wheels()
    j0 = JOURNAL.stat().st_size if JOURNAL.is_file() else 0
    reply = http(
        "/api/bench/motor-test",
        body={
            "motor": motor,
            "throttle_pct": throttle,
            "duration_s": duration,
            "use_pwm": False,
        },
    )
    if reply.get("ok") is not True:
        blocked(f"MT rejected {motor} {throttle}%: {reply}")
    print(f"+ MT {motor} {throttle}% / {duration}s", flush=True)
    samples = sample_during(motor, duration + 0.4)
    time.sleep(0.4)
    settled2 = wheels()
    time.sleep(0.3)
    settled2 = wheels()
    jd = journal_since(j0)
    pk = peak(samples, motor)
    texts = [r for r in jd if r.get("kind") == "STATUSTEXT"]
    acks = [r for r in jd if r.get("kind") == "COMMAND_ACK"]
    arms = [r for r in jd if r.get("kind") == "ARM_STATE"]
    stall = any(s.get("stall_abort") for s in samples)
    duty_ab = any(s.get("duty_abort") for s in samples)
    spin = pk["rpm_abs_max"] >= RPM_SPIN_MIN
    stopped = abs(float(side_for(motor, settled2).get("rpm") or 0)) < 1.0 and abs(
        float(side_for(motor, settled2).get("duty") or 0)
    ) < 0.005
    step = {
        "motor": motor,
        "throttle_pct": throttle,
        "duration_s": duration,
        "request": reply,
        "before": before,
        "samples": samples,
        "settled": settled2,
        "peaks": pk,
        "command_acks": acks,
        "arm_states": arms[-12:],
        "statustext": texts,
        "stall_abort": stall,
        "duty_abort_triggered": duty_ab,
        "spin_confirmed": spin,
        "stopped": stopped,
    }
    print(
        f"  rpm={pk['rpm_abs_max']} duty={pk['duty_abs_max']} "
        f"Im={pk['motor_current_abs_max']} Ib={pk['battery_current_abs_max']} "
        f"fault={pk['fault_codes']} spin={spin} stall={stall} "
        f"duty_abort={duty_ab} stopped={stopped} acks={len(acks)}",
        flush=True,
    )
    return step


def ensure_service_release(log: dict) -> None:
    """Recover SERVICE+RELEASE after stall/serial hiccup; never launch MT here."""
    svc = http("/api/service/status")
    if svc.get("service_mode") is not True:
        enter = http(
            "/api/service/enter",
            body={"actor_id": 44, "actor": "day44-breakaway-reenter"},
        )
        log.setdefault("reenters", []).append(enter)
        if enter.get("ok") is not True and enter.get("state") != "ENTERED":
            blocked(f"reenter failed: {enter}")
        time.sleep(0.3)
    pwm = wheels().get("brake_pwm") or {}
    if pwm.get("servo5_raw_us") != 2000 or pwm.get("servo6_raw_us") != 2000:
        http("/api/bench/brakes/release", body={})
        wait_pwm(True)


def run_motor(log: dict, motor: str) -> bool:
    """Return True if spin confirmed and stopped."""
    for throttle, duration in STEPS:
        ensure_service_release(log)
        # wait residual MT / currents settle before next command
        for _ in range(20):
            w = wheels()
            if (w.get("armed") or {}).get("value") == "DISARMED" and abs(
                float(side_for(motor, w).get("motor_current_a") or 0)
            ) < 0.5:
                break
            time.sleep(0.2)
        step = run_step(motor, throttle, duration)
        log["results"].append(step)
        if step["duty_abort_triggered"]:
            log["state"] = "DUTY_ABORT_STOP"
            log["stop_motor"] = motor
            return False
        if step["spin_confirmed"]:
            if not step["stopped"]:
                time.sleep(1.0)
                step["settled_retry"] = wheels()
                step["stopped"] = abs(
                    float(side_for(motor, step["settled_retry"]).get("rpm") or 0)
                ) < 1.0
            log[f"spin_throttle_{motor}"] = throttle
            return True
        # stall/no-spin: settle, recover RELEASE, escalate (FREE_SPIN PASS breakaway)
        time.sleep(1.2)
        ensure_service_release(log)
    log["state"] = "NO_SPIN_AFTER_LADDER"
    log["stop_motor"] = motor
    return False


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--i-have-live-admission", action="store_true", required=True)
    ap.add_argument("--motors-reconnected", action="store_true", required=True)
    ap.add_argument("--platform-secured", action="store_true", required=True)
    ap.add_argument("--stop-in-hand", action="store_true", required=True)
    ap.add_argument("--free-spin-pass-operator", action="store_true", required=True)
    args = ap.parse_args()

    if not INHIBIT.is_file():
        blocked("inhibit missing")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked(f"STOP/movement: {stop}")
    svc = http("/api/service/status")
    lim = svc.get("limits") or {}
    if abs(float(lim.get("duty_abort", 0)) - DUTY_ABORT) > 1e-6:
        blocked(f"duty_abort mismatch: {lim}")
    if float(lim.get("throttle_pct_max", 0)) < 15.0:
        blocked(f"throttle ceiling too low: {lim}")

    log = {
        "base_commit_hint": "8656048+",
        "free_spin_operator_pass": True,
        "hypothesis": "breakaway_torque_under_uavcan_low_duty",
        "stand": {"limits": lim, "vesc_before": wheels()},
        "results": [],
    }

    code = 0
    try:
        enter = http(
            "/api/service/enter",
            body={"actor_id": 44, "actor": "day44-breakaway-mt"},
        )
        if enter.get("ok") is not True and enter.get("state") != "ENTERED":
            blocked(f"enter failed: {enter}")
        log["enter"] = enter
        http("/api/bench/brakes/release", body={})
        log["release_pwm"] = wait_pwm(True)
        print("RELEASE", log["release_pwm"], flush=True)

        if not run_motor(log, "C"):
            code = 2
        else:
            print("C_SPIN_OK → D", flush=True)
            if not run_motor(log, "D"):
                code = 3
            else:
                log["state"] = "BREAKAWAY_MT_PASS"
    except SystemExit:
        raise
    except Exception:
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass
        raise
    finally:
        if "apply_pwm" not in log:
            try:
                restore(log)
            except Exception as exc:
                log["final_restore_error"] = f"{type(exc).__name__}:{exc}"
        final = http("/api/service/status")
        log["final"] = final
        log["final_wheels"] = wheels()
        OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "summary": log.get("state"),
                "spin_C": log.get("spin_throttle_C"),
                "spin_D": log.get("spin_throttle_D"),
                "apply_pwm": log.get("apply_pwm"),
                "results": [
                    {
                        "motor": r["motor"],
                        "throttle_pct": r["throttle_pct"],
                        "peaks": r["peaks"],
                        "spin": r["spin_confirmed"],
                        "stall": r["stall_abort"],
                        "duty_abort": r["duty_abort_triggered"],
                        "stopped": r["stopped"],
                    }
                    for r in log["results"]
                ],
                "out": str(OUT),
            },
            indent=2,
            default=str,
        )
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
