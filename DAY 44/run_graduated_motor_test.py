#!/usr/bin/env python3
"""Graduated SERVICE MODE Motor Test: 5%/1s → 10%/2s → 15%/5s for C then D.

Does nothing without:
  --i-have-live-admission --motors-reconnected --platform-secured

Does not change VESC config, Lua, or ARM. Restores APPLY/exit and leaves
SERVICE inactive. ExternalNav TX may remain if already admitted under WEB MANUAL.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
BOOT = Path("/proc/sys/kernel/random/boot_id")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
STEPS = ((5.0, 1.0), (10.0, 2.0), (15.0, 5.0))
MOTORS = ("C", "D")
JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/motor-test-journal.jsonl")
HOLD_JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl")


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


def snapshot_wheels() -> dict:
    tel = http("/api/service/telemetry")
    return {
        "armed": tel.get("armed"),
        "brake_pwm": tel.get("brake_pwm"),
        "left": tel.get("left"),
        "right": tel.get("right"),
        "service": tel.get("service"),
    }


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
    return {
        "boot": BOOT.read_text().strip(),
        "status": status,
        "stop": stop,
        "dropin_has_tx": "--externalnav-tx" in dropin,
        "wheels": snapshot_wheels(),
    }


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


def journal_tail(path: Path, n: int = 80) -> list:
    if not path.is_file():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            out.append({"raw": line})
    return out


def sample_during(duration: float, period: float = 0.35) -> list:
    samples = []
    deadline = time.monotonic() + duration
    while True:
        samples.append({"t": time.time(), **snapshot_wheels()})
        if time.monotonic() >= deadline:
            break
        time.sleep(period)
    return samples


def run_mt(motor: str, throttle: float, duration: float) -> dict:
    before = snapshot_wheels()
    j0 = JOURNAL.stat().st_size if JOURNAL.is_file() else 0
    reply = http(
        "/api/bench/motor-test",
        post=True,
        body={"motor": motor, "throttle_pct": throttle, "duration_s": duration},
    )
    if reply.get("ok") is not True:
        blocked(f"MT rejected {motor} {throttle}%/{duration}s: {reply}")
    samples = sample_during(duration + 0.6)
    after_status = http("/api/bench/motor-test/status")
    after = snapshot_wheels()
    time.sleep(0.7)
    settled = snapshot_wheels()
    journal_new = []
    if JOURNAL.is_file():
        raw = JOURNAL.read_bytes()
        if len(raw) > j0:
            for line in raw[j0:].decode("utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    journal_new.append(json.loads(line))
                except json.JSONDecodeError:
                    journal_new.append({"raw": line})
    return {
        "motor": motor,
        "throttle_pct": throttle,
        "duration_s": duration,
        "request": reply,
        "before": before,
        "samples": samples,
        "after_status": after_status,
        "after": after,
        "settled": settled,
        "journal_delta": journal_new,
    }


def write_log(path_primary: Path, payload: dict) -> None:
    text = json.dumps(payload, indent=2, default=str) + "\n"
    try:
        path_primary.write_text(text, encoding="utf-8")
    except OSError:
        Path("/tmp/" + path_primary.name).write_text(text, encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    parser.add_argument("--motors-reconnected", action="store_true", required=True)
    parser.add_argument("--platform-secured", action="store_true", required=True)
    parser.add_argument("--release-only", action="store_true", help="enter+RELEASE then stop")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not (args.i_have_live_admission and args.motors_reconnected and args.platform_secured):
        blocked("admission flags required")

    pre = precheck()
    plan = {"pre": pre, "steps": STEPS, "motors": MOTORS, "dry_run": bool(args.dry_run)}
    if args.dry_run:
        print(json.dumps({"state": "DRY_RUN_READY", **plan}, indent=2))
        return 0

    log = {"pre": pre, "results": [], "journal_before_tail": journal_tail(JOURNAL, 20)}
    try:
        entered = http("/api/service/enter", post=True)
        if entered.get("ok") is not True:
            blocked(f"enter failed: {entered}")
        log["enter"] = entered
        released = http("/api/bench/brakes/release", post=True, body={})
        log["release"] = released
        pwm = wait_pwm(False)
        log["release_pwm"] = pwm
        log["release_wheels"] = snapshot_wheels()
        if args.release_only:
            log["state"] = "RELEASE_ONLY_HOLDING"
            print(json.dumps(log, indent=2, default=str))
            write_log(Path("/var/lib/ugv-day44-extnav-svc/release-only-log.json"), log)
            return 0
        for motor in MOTORS:
            for throttle, duration in STEPS:
                print(f"+ MT {motor} {throttle}% / {duration}s", flush=True)
                log["results"].append(run_mt(motor, throttle, duration))
        applied = http("/api/bench/brakes/apply", post=True, body={})
        log["apply"] = applied
        log["apply_pwm"] = wait_pwm(True)
        exited = http("/api/service/exit", post=True)
        log["exit"] = exited
        final = http("/api/service/status")
        if final.get("service_mode") is not False:
            blocked("service still active after exit")
        log["final"] = final
        log["final_wheels"] = snapshot_wheels()
        log["journal_after_tail"] = journal_tail(JOURNAL, 120)
        log["hold_journal_tail"] = journal_tail(HOLD_JOURNAL, 40)
        log["state"] = "MT_SEQUENCE_COMPLETE"
    except Exception:
        try:
            http("/api/service/stop", post=True, body={"emergency": True})
        except Exception:
            pass
        raise
    print(json.dumps(log, indent=2, default=str))
    write_log(Path("/var/lib/ugv-day44-extnav-svc/graduated-mt-log.json"), log)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
