#!/usr/bin/env python3
"""Continue physical MT while SERVICE+RELEASE already held (PWM 2000/2000)."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

STEPS = ((5.0, 1.0), (10.0, 2.0), (15.0, 5.0))
MOTORS = ("C", "D")
JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/motor-test-journal.jsonl")
HOLD_JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl")
OUT = Path("/var/lib/ugv-day44-extnav-svc/graduated-mt-log.json")


def http(path, post=False, body=None, port=8084):
    data = None
    headers = {}
    method = "GET"
    if post:
        method = "POST"
        data = json.dumps({} if body is None else body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        "http://127.0.0.1:%d%s" % (port, path), data=data, headers=headers, method=method
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.load(r)


def blocked(msg):
    raise RuntimeError("MT_BLOCKED: " + msg)


def snapshot():
    tel = http("/api/service/telemetry")
    return {
        "armed": tel.get("armed"),
        "brake_pwm": tel.get("brake_pwm"),
        "left": tel.get("left"),
        "right": tel.get("right"),
        "service": tel.get("service"),
    }


def journal_tail(path, n=80):
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out = []
    for line in lines[-n:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            out.append({"raw": line})
    return out


def sample_during(duration, period=0.35):
    samples = []
    deadline = time.monotonic() + duration
    while True:
        samples.append({"t": time.time(), **snapshot()})
        if time.monotonic() >= deadline:
            break
        time.sleep(period)
    return samples


def run_mt(motor, throttle, duration):
    before = snapshot()
    j0 = JOURNAL.stat().st_size if JOURNAL.is_file() else 0
    reply = http(
        "/api/bench/motor-test",
        post=True,
        body={"motor": motor, "throttle_pct": throttle, "duration_s": duration},
    )
    if reply.get("ok") is not True:
        blocked("MT rejected %s %s/%s: %s" % (motor, throttle, duration, reply))
    samples = sample_during(duration + 0.6)
    after_status = http("/api/bench/motor-test/status")
    after = snapshot()
    time.sleep(0.7)
    settled = snapshot()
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


def summarize_spin(result):
    motor = result["motor"]
    side = "left" if motor == "C" else "right"
    rpms = []
    duties = []
    for s in result["samples"]:
        wheel = s.get(side) or {}
        rpm = wheel.get("rpm")
        duty = wheel.get("duty")
        if isinstance(rpm, (int, float)):
            rpms.append(rpm)
        if isinstance(duty, (int, float)):
            duties.append(duty)
    settled_wheel = (result["settled"].get(side) or {})
    return {
        "side": side,
        "rpm_min": min(rpms) if rpms else None,
        "rpm_max": max(rpms) if rpms else None,
        "rpm_abs_max": max(abs(x) for x in rpms) if rpms else None,
        "duty_min": min(duties) if duties else None,
        "duty_max": max(duties) if duties else None,
        "duty_abs_max": max(abs(x) for x in duties) if duties else None,
        "settled_rpm": settled_wheel.get("rpm"),
        "settled_duty": settled_wheel.get("duty"),
        "settled_fault": settled_wheel.get("fault_code"),
        "rotated": bool(rpms) and max(abs(x) for x in rpms) > 1.0,
        "stopped": isinstance(settled_wheel.get("rpm"), (int, float))
        and abs(float(settled_wheel.get("rpm"))) < 1.0,
    }


log = {
    "pre": {
        "status": http("/api/service/status"),
        "stop": http("/api/production-stop"),
        "wheels": snapshot(),
    },
    "results": [],
    "summaries": [],
}
pre_pwm = (log["pre"]["wheels"].get("brake_pwm") or {})
if log["pre"]["status"].get("service_mode") is not True:
    blocked("service not active")
if pre_pwm.get("servo5_raw_us") != 2000 or pre_pwm.get("servo6_raw_us") != 2000:
    blocked("RELEASE PWM not held: %s" % pre_pwm)
if not log["pre"]["status"].get("release_keep_active"):
    blocked("release keep inactive")

try:
    for motor in MOTORS:
        for throttle, duration in STEPS:
            print("+ MT %s %s%% / %ss" % (motor, throttle, duration), flush=True)
            result = run_mt(motor, throttle, duration)
            summary = summarize_spin(result)
            result["summary"] = summary
            log["results"].append(result)
            log["summaries"].append({"motor": motor, "throttle_pct": throttle, "duration_s": duration, **summary})
            print(json.dumps({"motor": motor, "throttle_pct": throttle, **summary}, default=str), flush=True)
    log["apply"] = http("/api/bench/brakes/apply", post=True, body={})
    # wait APPLY pwm
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        p = (snapshot().get("brake_pwm") or {})
        if p.get("servo5_raw_us") == 999 and p.get("servo6_raw_us") == 999:
            log["apply_pwm"] = (p.get("servo5_raw_us"), p.get("servo6_raw_us"))
            break
        time.sleep(0.3)
    else:
        blocked("APPLY PWM timeout")
    log["exit"] = http("/api/service/exit", post=True)
    log["final"] = http("/api/service/status")
    log["final_wheels"] = snapshot()
    log["journal_after_tail"] = journal_tail(JOURNAL, 120)
    log["hold_journal_tail"] = journal_tail(HOLD_JOURNAL, 20)
    if log["final"].get("service_mode") is not False:
        blocked("service still active")
    log["state"] = "MT_SEQUENCE_COMPLETE"
except Exception as exc:
    try:
        http("/api/service/stop", post=True, body={"emergency": True})
    except Exception:
        pass
    log["state"] = "MT_FAILED"
    log["error"] = str(exc)
    OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"state": log["state"], "error": log["error"]}, indent=2))
    raise

OUT.write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")
print(json.dumps({"state": log["state"], "summaries": log["summaries"], "final_pwm": (log["final_wheels"].get("brake_pwm") or {})}, indent=2, default=str))
