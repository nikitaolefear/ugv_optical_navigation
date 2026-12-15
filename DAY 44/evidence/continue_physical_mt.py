#!/usr/bin/env python3
"""Continue physical MT while SERVICE+RELEASE already held at PWM 2000/2000."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

# reuse helpers by importing sibling module path
import importlib.util

spec = importlib.util.spec_from_file_location(
    "run_physical_mt_visodom", "/tmp/day44-mt-journal/run_physical_mt_visodom.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

OUT = Path("/home/ugvs2/.local/state/ugv-hmi/physical-mt-visodom.json")


def main():
    http = mod.http
    blocked = mod.blocked
    wheels = mod.wheels
    wait_pwm = mod.wait_pwm
    run_step = mod.run_step
    restore = mod.restore
    STEPS = mod.STEPS
    RPM_SPIN_MIN = mod.RPM_SPIN_MIN

    svc = http("/api/service/status")
    if svc.get("service_mode") is not True:
        blocked("SERVICE not active")
    pwm = wheels().get("brake_pwm") or {}
    if pwm.get("servo5_raw_us") != 2000 or pwm.get("servo6_raw_us") != 2000:
        blocked(f"RELEASE PWM not held: {pwm}")

    log = {
        "stand": {
            "continued_from_release": True,
            "service": svc,
            "release_pwm": {
                "servo5_raw_us": pwm.get("servo5_raw_us"),
                "servo6_raw_us": pwm.get("servo6_raw_us"),
                "brake_command": pwm.get("brake_command"),
            },
            "vesc_before": wheels(),
            "nav": http("/api/externalnav"),
        },
        "results": [],
    }
    print(
        "CONTINUE_MT release",
        log["stand"]["release_pwm"],
        "keep_ok",
        svc.get("release_keep_ok"),
        flush=True,
    )

    try:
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
                    print(f"skip {motor} {throttle}% NO_SPIN", flush=True)
                    continue
                print(f"+ MT {motor} {throttle}% / {duration}s", flush=True)
                step = run_step(motor, throttle, duration)
                log["results"].append(step)
                print(
                    f"  rpm={step['peaks']['rpm_abs_max']} duty={step['peaks']['duty_abs_max']} "
                    f"I={step['peaks']['current_abs_max']} armed_n={step['peaks']['armed_samples']} "
                    f"acks={len(step['command_acks'])} spin={step['spin_confirmed']} "
                    f"premature={step['premature_arm_end']} duty_abort={step['duty_abort_triggered']} "
                    f"stopped={step['stopped']} texts={[t.get('text') for t in step['statustext']]}",
                    flush=True,
                )
                # keep RELEASE alive
                pwm_now = wheels().get("brake_pwm") or {}
                if pwm_now.get("servo5_raw_us") != 2000:
                    print("WARN release pwm drifted", pwm_now, flush=True)
                if step["duty_abort_triggered"]:
                    blocked(f"duty abort {motor} {throttle}")
                if step["premature_arm_end"] and not step["spin_confirmed"]:
                    log["state"] = "PREMATURE_ARM_STOP"
                    log["stop_reason"] = {
                        "motor": motor,
                        "throttle_pct": throttle,
                        "statustext": step["statustext"],
                        "acks": step["command_acks"],
                        "arms": step["arm_states"],
                        "servos": step["servos"],
                        "peaks": step["peaks"],
                    }
                    restore(log)
                    OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
                    print(json.dumps({"summary": log["state"], "stop_reason": log["stop_reason"]}, indent=2, default=str))
                    return 2
                escalated = bool(step["spin_confirmed"])
                if not step["stopped"]:
                    time.sleep(1.0)
                    step["settled_retry"] = wheels()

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
                "apply_pwm": log.get("apply_pwm"),
                "results": [
                    {
                        "motor": r.get("motor"),
                        "throttle_pct": r.get("throttle_pct"),
                        "skipped": r.get("skipped"),
                        "reason": r.get("reason"),
                        "spin": r.get("spin_confirmed"),
                        "peaks": r.get("peaks"),
                        "acks": len(r.get("command_acks") or []),
                        "arm_true_n": (r.get("peaks") or {}).get("armed_samples"),
                        "premature": r.get("premature_arm_end"),
                        "stopped": r.get("stopped"),
                        "texts": [t.get("text") for t in (r.get("statustext") or [])],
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
