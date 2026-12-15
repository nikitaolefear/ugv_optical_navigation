#!/usr/bin/env python3
"""SERVICE RELEASE + wait PWM 2000/2000. Physical free-spin confirm is operator flag.

No UGVTRACTN1 motion. No Motor Test. Restores APPLY on exit unless --leave-released.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

PORT = 8084
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-release-physical-confirm.json")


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
    raise SystemExit(f"RELEASE_BLOCKED: {msg}")


def pwm_now():
    tel = http("/api/service/telemetry")
    return tel.get("brake_pwm") or {}, tel


def wait_pwm(want5, want6, seconds=45):
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        pwm, _ = pwm_now()
        last = pwm
        if (
            pwm.get("servo5_raw_us") == want5
            and pwm.get("servo6_raw_us") == want6
            and pwm.get("servo_state") == "FRESH"
        ):
            return pwm
        time.sleep(0.25)
    blocked(f"PWM not {want5}/{want6}: {last}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare-only", action="store_true")
    ap.add_argument("--motor-reconnect-admitted", action="store_true")
    ap.add_argument("--fm-ready", action="store_true")
    ap.add_argument("--wheels-hung", action="store_true")
    ap.add_argument("--stop-in-hand", action="store_true")
    ap.add_argument("--operator-admit-release", action="store_true")
    ap.add_argument("--physical-brakes-free-confirmed", action="store_true")
    ap.add_argument("--leave-released", action="store_true")
    args = ap.parse_args()

    plan = {
        "path": "SERVICE enter → BRAKE_RELEASE → PWM 2000/2000 → operator physical confirm → APPLY",
        "no_motor_test": True,
        "no_ugvtractn1": True,
        "duty_limit_unchanged": 0.02,
    }
    if args.prepare_only:
        OUT.write_text(json.dumps({"prepare": plan}, indent=2, ensure_ascii=False) + "\n")
        print(json.dumps(plan, indent=2, ensure_ascii=False))
        return

    for flag, name in (
        (args.motor_reconnect_admitted, "motor-reconnect-admitted"),
        (args.fm_ready, "fm-ready"),
        (args.wheels_hung, "wheels-hung"),
        (args.stop_in_hand, "stop-in-hand"),
        (args.operator_admit_release, "operator-admit-release"),
    ):
        if not flag:
            blocked(f"missing --{name}")

    log = {"plan": plan, "steps": []}
    enter = http("/api/service/enter", body={"actor_id": 44, "actor": "day44-release"})
    log["steps"].append({"enter": enter})
    if not enter.get("ok") and not enter.get("service_mode"):
        blocked(f"service enter failed: {enter}")

    try:
        rel = http("/api/bench/brakes/release", body={})
        log["steps"].append({"release_tx": rel})
        pwm = wait_pwm(2000, 2000)
        log["steps"].append({"pwm_released": pwm})
        print("RELEASE_PWM_OK", pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us"), flush=True)

        if not args.physical_brakes_free_confirmed:
            log["summary"] = "AWAITING_PHYSICAL_BRAKE_FREE_CONFIRM"
            log["instruction"] = (
                "Оператор: підтвердити руками вільне обертання вивішених коліс, "
                "потім повторити з --physical-brakes-free-confirmed"
            )
        else:
            log["summary"] = "PHYSICAL_BRAKES_FREE_CONFIRMED"
            log["physical_brakes_free"] = True

        if not args.leave_released:
            http("/api/bench/brakes/apply", body={})
            pwm_a = wait_pwm(999, 999)
            log["steps"].append({"pwm_apply": pwm_a})
            http("/api/service/exit", body={"actor_id": 44, "actor": "day44-release"})
            log["steps"].append({"service_exit": True})
    except Exception:
        try:
            http("/api/bench/brakes/apply", body={})
            http("/api/service/exit", body={"actor_id": 44, "actor": "day44-release"})
        except Exception:
            pass
        raise

    OUT.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"summary": log.get("summary"), "out": str(OUT)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
