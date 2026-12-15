#!/usr/bin/env python3
"""Physical Motor Test after VisOdom fix. Adaptive 5→10→15 only if rotation seen.

Requires --i-have-live-admission --motors-reconnected --platform-secured --stop-in-hand.
No VESC change, no PWM throttle_type bypass, no ARMING_CHECK weaken.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

PORT = 8084
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/motor-test-journal.jsonl")
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/physical-mt-visodom.json")
# SERVICE interim measured abort (Owner service_mode). Ceiling wish 0.27 is NOT active here.
DUTY_ABORT = 0.08
RPM_SPIN_MIN = 30.0  # controlled rotation gate for escalation
# Find-min ladder stays at/near 5% until free-spin + spin confirmed; no jump to 27%.
STEPS = ((5.0, 5.0), (7.0, 5.0), (10.0, 5.0), (15.0, 5.0))


def http(path, *, body=None, port=PORT):
    data = None
    headers = {}
    method = "GET"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
        method = "POST"
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method=method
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


def peak(samples, motor: str) -> dict:
    rpms, duties, currents, faults = [], [], [], []
    armed_true = 0
    for s in samples:
        w = side_for(motor, s)
        if isinstance(w.get("rpm"), (int, float)):
            rpms.append(float(w["rpm"]))
        if isinstance(w.get("duty"), (int, float)):
            duties.append(float(w["duty"]))
        if isinstance(w.get("motor_current_a"), (int, float)):
            currents.append(float(w["motor_current_a"]))
        if w.get("fault_code") is not None:
            faults.append(w.get("fault_code"))
        av = (s.get("armed") or {}).get("value")
        if av == "ARMED":
            armed_true += 1
    return {
        "rpm_abs_max": max((abs(x) for x in rpms), default=0.0),
        "duty_abs_max": max((abs(x) for x in duties), default=0.0),
        "current_abs_max": max((abs(x) for x in currents), default=0.0),
        "fault_codes": sorted(set(faults)),
        "armed_samples": armed_true,
        "n": len(samples),
    }


def wait_pwm(release: bool, seconds=20):
    want = (2000, 2000) if release else (999, 999)
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        pwm = (wheels().get("brake_pwm") or {})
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


def sample_during(duration: float, period: float = 0.2) -> list:
    samples = []
    deadline = time.monotonic() + duration
    while True:
        samples.append({"t": time.time(), **wheels()})
        # live duty abort
        for side in ("left", "right"):
            d = (samples[-1].get(side) or {}).get("duty")
            if isinstance(d, (int, float)) and abs(d) > DUTY_ABORT:
                samples[-1]["duty_abort"] = True
                return samples
        if time.monotonic() >= deadline:
            break
        time.sleep(period)
    return samples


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
    samples = sample_during(duration + 0.8)
    time.sleep(0.5)
    after = wheels()
    settled = wheels()
    time.sleep(0.4)
    settled2 = wheels()
    jd = journal_since(j0)
    kinds = {}
    for row in jd:
        k = row.get("kind")
        kinds[k] = kinds.get(k, 0) + 1
    pk = peak(samples, motor)
    texts = [r for r in jd if r.get("kind") == "STATUSTEXT"]
    arms = [r for r in jd if r.get("kind") == "ARM_STATE"]
    acks = [r for r in jd if r.get("kind") == "COMMAND_ACK"]
    servos = [r for r in jd if r.get("kind") == "SERVO_OUTPUT_RAW"]
    premature = False
    armed_txt = [t for t in texts if "Throttle armed" in str(t.get("text") or "")]
    disarmed_txt = [t for t in texts if "Throttle disarmed" in str(t.get("text") or "")]
    if armed_txt and disarmed_txt:
        ta = float(armed_txt[0].get("t") or 0)
        td = float(disarmed_txt[0].get("t") or 0)
        # Disarm much sooner than commanded duration → premature ARM/MT end.
        if ta and td and (td - ta) < max(0.6, 0.25 * duration):
            premature = True
    st = http("/api/bench/motor-test/status")
    aborted_duty = any(s.get("duty_abort") for s in samples)
    return {
        "motor": motor,
        "throttle_pct": throttle,
        "duration_s": duration,
        "request": reply,
        "before": before,
        "samples": samples,
        "after": after,
        "settled": settled2,
        "peaks": pk,
        "journal_kind_counts": kinds,
        "command_acks": acks,
        "arm_states": arms[-12:],
        "servos": servos[-12:],
        "statustext": texts,
        "mt_status": st,
        "premature_arm_end": premature,
        "duty_abort_triggered": aborted_duty,
        "spin_confirmed": pk["rpm_abs_max"] >= RPM_SPIN_MIN,
        "stopped": abs((side_for(motor, settled2).get("rpm") or 0)) < 1.0
        and abs((side_for(motor, settled2).get("duty") or 0)) < 0.005,
    }


def restore(log: dict) -> None:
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
            body={"actor_id": 44, "actor": "day44-physical-mt"},
        )
    except Exception as exc:
        log["exit_error"] = f"{type(exc).__name__}:{exc}"
        try:
            http("/api/service/stop", body={"emergency": True})
        except Exception:
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--i-have-live-admission", action="store_true", required=True)
    ap.add_argument("--motors-reconnected", action="store_true", required=True)
    ap.add_argument("--platform-secured", action="store_true", required=True)
    ap.add_argument("--stop-in-hand", action="store_true", required=True)
    ap.add_argument(
        "--free-spin-confirmed",
        action="store_true",
        required=True,
        help="Wheel free-spin verified by hand with traction de-energized (RELEASE+DISARMED)",
    )
    ap.add_argument("--release-only", action="store_true")
    args = ap.parse_args()

    if not INHIBIT.is_file():
        blocked("inhibit missing")
    if not args.free_spin_confirmed:
        blocked("free-spin not confirmed")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked(f"STOP/movement: {stop}")
    drop = DROPIN.read_text(encoding="utf-8")
    if "VESC_ISOLATED_WEB_MANUAL" not in drop:
        blocked("not WEB MANUAL")
    svc = http("/api/service/status")
    lim = svc.get("limits") or {}
    if float(lim.get("throttle_pct_max", 0)) < 15 or float(lim.get("duration_s_max", 0)) < 5:
        blocked(f"limits: {lim}")
    if float(lim.get("duty_abort", 1)) > DUTY_ABORT:
        blocked("duty_abort weakened")

    log = {
        "stand": {
            "inhibit": True,
            "stop_latch": True,
            "movement_allowed": False,
            "motors_reconnected_flag": True,
            "platform_secured_flag": True,
            "stop_in_hand_flag": True,
            "vesc_before": wheels(),
            "nav": http("/api/externalnav"),
            "dropin_tx": "--externalnav-tx" in drop,
            "limits": lim,
        },
        "results": [],
    }

    try:
        enter = http(
            "/api/service/enter",
            body={"actor_id": 44, "actor": "day44-physical-mt"},
        )
        if enter.get("ok") is not True and enter.get("state") != "ENTERED":
            blocked(f"enter failed: {enter}")
        log["enter"] = enter
        # VisOdom must stay healthy in SERVICE
        time.sleep(0.5)
        diag = http("/api/owner-diagnostics")
        health = int((diag.get("sys_status") or {}).get("health") or 0)
        log["service_prearm"] = {
            "prearm_healthy": bool(health & (1 << 28)),
            "vision_healthy": bool(health & (1 << 7)),
            "nav": http("/api/externalnav"),
        }
        if not log["service_prearm"]["prearm_healthy"]:
            blocked("PREARM not healthy in SERVICE")

        rel = http("/api/bench/brakes/release", body={})
        log["release"] = rel
        log["release_pwm"] = wait_pwm(True)
        log["release_wheels"] = wheels()
        print(
            "RELEASE_PWM",
            log["release_pwm"],
            "cmd",
            (log["release_wheels"].get("brake_pwm") or {}).get("brake_command"),
            flush=True,
        )
        if args.release_only:
            log["state"] = "RELEASE_ONLY"
            OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
            print(json.dumps({"summary": log["state"], "release_pwm": log["release_pwm"]}, indent=2))
            return 0

        for motor in ("C", "D"):
            escalated = True
            for throttle, duration in STEPS:
                if not escalated and throttle > 5.0:
                    log["results"].append(
                        {
                            "motor": motor,
                            "throttle_pct": throttle,
                            "skipped": True,
                            "reason": "NO_SPIN_AT_LOWER_STEP",
                        }
                    )
                    continue
                print(f"+ MT {motor} {throttle}% / {duration}s", flush=True)
                step = run_step(motor, throttle, duration)
                log["results"].append(step)
                print(
                    f"  peaks rpm={step['peaks']['rpm_abs_max']} duty={step['peaks']['duty_abs_max']} "
                    f"I={step['peaks']['current_abs_max']} armed_n={step['peaks']['armed_samples']} "
                    f"spin={step['spin_confirmed']} premature={step['premature_arm_end']} "
                    f"duty_abort={step['duty_abort_triggered']} stopped={step['stopped']}",
                    flush=True,
                )
                if step["duty_abort_triggered"]:
                    blocked(f"duty abort on {motor} {throttle}%")
                if step["premature_arm_end"] and not step["spin_confirmed"]:
                    log["state"] = "PREMATURE_ARM_STOP"
                    log["stop_reason"] = {
                        "motor": motor,
                        "throttle_pct": throttle,
                        "statustext": step["statustext"],
                        "acks": step["command_acks"],
                        "arms": step["arm_states"],
                    }
                    restore(log)
                    OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
                    print(json.dumps({"summary": log["state"], "stop_reason": log["stop_reason"]}, indent=2, default=str))
                    return 2
                escalated = bool(step["spin_confirmed"])
                if not step["stopped"]:
                    # wait extra for stop
                    time.sleep(1.0)
                    step["settled_retry"] = wheels()
                    step["stopped"] = abs(
                        (side_for(motor, step["settled_retry"]).get("rpm") or 0)
                    ) < 1.0

        restore(log)
        final = http("/api/service/status")
        log["final"] = final
        log["final_wheels"] = wheels()
        if final.get("service_mode") is not False:
            blocked("SERVICE still active")
        log["state"] = "PHYSICAL_MT_COMPLETE"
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
                        "motor": r.get("motor"),
                        "throttle_pct": r.get("throttle_pct"),
                        "skipped": r.get("skipped"),
                        "spin": r.get("spin_confirmed"),
                        "peaks": r.get("peaks"),
                        "acks": len(r.get("command_acks") or []),
                        "premature": r.get("premature_arm_end"),
                        "stopped": r.get("stopped"),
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
