#!/usr/bin/env python3
"""Graduated SERVICE MODE Motor Test: 5%/1s → 10%/2s → 15%/5s for C then D.

Does nothing without:
  --i-have-live-admission --motors-reconnected --platform-secured

Does not change VESC config, Lua, ExternalNav, or ARM. Restores APPLY/exit
and leaves SERVICE inactive. ExternalNav TX is not used.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

UNIT = "ugv-hmi.service"
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
BOOT = Path("/proc/sys/kernel/random/boot_id")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
STEPS = ((5.0, 1.0), (10.0, 2.0), (15.0, 5.0))
MOTORS = ("C", "D")


def http(path, *, port=8084, post=False, body=None):
    data = None
    headers = {}
    if post:
        payload = body if body is not None else {}
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method="POST" if post else "GET"
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        return json.load(resp)


def blocked(msg: str) -> None:
    raise SystemExit(f"MT_BLOCKED: {msg}")


def precheck() -> dict:
    if not INHIBIT.is_file():
        blocked("inhibit missing")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked("STOP/movement not protected")
    status = http("/api/service/status")
    limits = status.get("limits") or {}
    if float(limits.get("throttle_pct_max", 0)) < 15.0 or float(limits.get("duration_s_max", 0)) < 5.0:
        blocked(f"limits missing: {limits}")
    if float(limits.get("duty_abort", 1)) > 0.02:
        blocked("duty_abort weakened")
    dropin = DROPIN.read_text(encoding="utf-8")
    if "VESC_ISOLATED_WEB_MANUAL" not in dropin:
        blocked("Owner is not on WEB MANUAL isolated profile")
    if "--externalnav-tx" in dropin:
        blocked("ExternalNav TX must stay off for this MT window")
    return {"boot": BOOT.read_text().strip(), "status": status, "stop": stop}


def wait_pwm(apply: bool, seconds=15):
    want = (999, 999) if apply else (2000, 2000)
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        tel = http("/api/service/telemetry")
        pwm = tel.get("brake_pwm") or {}
        last = (pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us"))
        if last == want and pwm.get("servo_state") == "FRESH":
            return last
        time.sleep(0.3)
    blocked(f"PWM not {want}: {last}")


def run_mt(motor: str, throttle: float, duration: float) -> dict:
    reply = http(
        "/api/bench/motor-test",
        post=True,
        body={"motor": motor, "throttle_pct": throttle, "duration_s": duration},
    )
    if reply.get("ok") is not True:
        blocked(f"MT rejected {motor} {throttle}%/{duration}s: {reply}")
    time.sleep(duration + 0.8)
    queue = http("/api/bench/motor-test/status")
    return {"request": reply, "after": queue, "motor": motor, "throttle_pct": throttle, "duration_s": duration}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    parser.add_argument("--motors-reconnected", action="store_true", required=True)
    parser.add_argument("--platform-secured", action="store_true", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not (args.i_have_live_admission and args.motors_reconnected and args.platform_secured):
        blocked("admission flags required")

    pre = precheck()
    plan = {"pre": pre, "steps": STEPS, "motors": MOTORS, "dry_run": bool(args.dry_run)}
    if args.dry_run:
        print(json.dumps({"state": "DRY_RUN_READY", **plan}, indent=2))
        return 0

    log = {"pre": pre, "results": []}
    try:
        entered = http("/api/service/enter", post=True)
        if entered.get("ok") is not True:
            blocked(f"enter failed: {entered}")
        released = http("/api/bench/brakes/release", post=True, body={})
        log["release"] = released
        wait_pwm(False)
        for motor in MOTORS:
            for throttle, duration in STEPS:
                print(f"+ MT {motor} {throttle}% / {duration}s", flush=True)
                log["results"].append(run_mt(motor, throttle, duration))
        http("/api/bench/brakes/apply", post=True, body={})
        wait_pwm(True)
        exited = http("/api/service/exit", post=True)
        log["exit"] = exited
        final = http("/api/service/status")
        if final.get("service_mode") is not False:
            blocked("service still active after exit")
        log["final"] = final
        log["state"] = "MT_SEQUENCE_COMPLETE"
    except Exception:
        try:
            http("/api/service/stop", post=True, body={"emergency": True})
        except Exception:
            pass
        raise
    print(json.dumps(log, indent=2, default=str))
    out = Path("/var/lib/ugv-day44-extnav-svc/graduated-mt-log.json")
    try:
        out.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
    except OSError:
        Path("/tmp/graduated-mt-log.json").write_text(
            json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
