#!/usr/bin/env python3
"""Restore UGVB profile + HOLD-only Owner after SERVICE=3 Lua assert blocker."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")
KEEP_PID = Path("/tmp/day43-keep-lease.pid")
RESULT = Path("/tmp/day43-restore-after-blocker.json")


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw.decode() or "{}")
        except Exception:
            return e.code, {"raw": raw.decode(errors="replace")[:400]}
    except Exception as e:
        return None, {"error": str(e)}


def wait_owner(timeout=40):
    deadline = time.time() + timeout
    while time.time() < deadline:
        code, d = http("GET", "http://127.0.0.1:8084/api/production-stop")
        if code == 200 and isinstance(d, dict) and "stop_latch" in d:
            return d
        time.sleep(0.5)
    raise SystemExit("OWNER_NOT_READY")


def wait_bench_done(timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")[1]


def main():
    out = {"boot": BOOT, "steps": []}
    # kill KEEP helpers
    if KEEP_PID.exists():
        try:
            pid = int(KEEP_PID.read_text().strip())
            os.kill(pid, signal.SIGTERM)
            out["steps"].append({"killed_keep_pid": pid})
        except Exception as e:
            out["steps"].append({"keep_kill_error": str(e)})
        KEEP_PID.unlink(missing_ok=True)
    subprocess.call(["pkill", "-f", "day43-keep-lease.py"])

    wait_owner()
    # APPLY first
    http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
    time.sleep(0.5)

    # Restore valid Lua profile SERVICE=0 (FC rejects 3)
    for name, value in (("UGVB_SERVICE", 0.0), ("UGVB_APPLY_ONLY", 0.0)):
        code, reply = http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        st = wait_bench_done()
        out["steps"].append({"param_set": name, "code": code, "reply": reply, "last": st.get("last")})
        time.sleep(0.3)

    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    st = wait_bench_done(timeout=12)
    out["steps"].append({"scripting_restart": {"code": code, "reply": reply, "last": st.get("last")}})
    time.sleep(3.0)

    # Remove isolated service drop-in → HOLD-only
    if DROPIN.exists():
        DROPIN.unlink()
        out["steps"].append({"removed_dropin": str(DROPIN)})
    subprocess.check_call(["systemctl", "daemon-reload"])
    subprocess.check_call(["systemctl", "restart", "ugv-hmi.service"])
    time.sleep(3)
    prod = wait_owner()
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")[1]
    tel = http("GET", "http://127.0.0.1:8082/api/telemetry")[1]
    texts = [
        t.get("text")
        for t in (diag.get("statustext") or [])[-20:]
        if isinstance(t, dict)
    ]
    pwm = diag.get("brake_pwm") or {}
    out["final"] = {
        "owner_active": subprocess.check_output(["systemctl", "is-active", "ugv-hmi.service"], text=True).strip(),
        "stop_latch": prod.get("stop_latch"),
        "web_brake": prod.get("web_brake"),
        "brake_release": prod.get("brake_release"),
        "movement_allowed": prod.get("movement_allowed"),
        "armed": tel.get("armed"),
        "sole": (tel.get("vesc_rtdata") or {}).get("sole_serial_owner"),
        "pwm": {
            "servo5_raw_us": pwm.get("servo5_raw_us"),
            "servo6_raw_us": pwm.get("servo6_raw_us"),
            "brake_command": pwm.get("brake_command"),
        },
        "statustext_tail": texts,
        "cmdline": subprocess.check_output(["pgrep", "-af", "stop_latch_test.hold_runner"], text=True).strip(),
    }
    RESULT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out["final"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if os.geteuid() != 0:
        raise SystemExit("need root")
    main()
