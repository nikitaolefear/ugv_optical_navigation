#!/usr/bin/env python3
"""Re-assert WEB MANUAL RELEASE and hold KEEP for operator L/R confirm."""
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

KEEP_PID = Path("/tmp/day43-keep-lease.pid")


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


def pwm():
    _, d = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return d.get("brake_pwm") or {}


def production():
    return http("GET", "http://127.0.0.1:8084/api/production-stop")[1]


def kill_keep():
    if KEEP_PID.exists():
        try:
            os.kill(int(KEEP_PID.read_text().strip()), signal.SIGTERM)
        except Exception:
            pass
        KEEP_PID.unlink(missing_ok=True)
    subprocess.call(["pkill", "-f", "day43-keep-lease.py"])


def main():
    kill_keep()
    time.sleep(0.5)
    print("before", pwm(), production().get("brake_release"), flush=True)
    # APPLY then RELEASE for clean lease
    http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
    time.sleep(1.0)
    # wait BENCH_READY
    for _ in range(40):
        prod = production()
        if prod.get("brake_release") == "BENCH_READY":
            break
        time.sleep(0.25)
    print("ready", production().get("brake_release"), production().get("web_brake"), flush=True)
    rid = str(uuid.uuid4())
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    print("RELEASE", code, reply, flush=True)
    helper = Path("/tmp/day43-keep-lease.py")
    helper.write_text(
        f"""#!/usr/bin/env python3
import json, time, urllib.request
RID={rid!r}
while True:
    body=json.dumps({{"request_id": RID}}).encode()
    req=urllib.request.Request("http://127.0.0.1:8084/api/bench/brakes/keep", data=body, method="POST")
    req.add_header("Content-Type","application/json")
    try:
        with urllib.request.urlopen(req, timeout=3) as r:
            print(r.read().decode()[:120], flush=True)
    except Exception as e:
        print("KEEP_ERR", e, flush=True)
    time.sleep(0.2)
""",
        encoding="utf-8",
    )
    log = open("/tmp/day43-keep-lease.log", "w")
    proc = subprocess.Popen(
        ["/usr/bin/python3", str(helper)],
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    KEEP_PID.write_text(str(proc.pid), encoding="ascii")
    released = False
    last = None
    for _ in range(40):
        last = pwm()
        s5, s6 = last.get("servo5_raw_us"), last.get("servo6_raw_us")
        print("sample", s5, s6, last.get("brake_command"), flush=True)
        if s5 not in (None, 999) and s6 not in (None, 999):
            released = True
            break
        time.sleep(0.25)
    # hold a few more samples to show stability
    stable = []
    for _ in range(10):
        cur = pwm()
        stable.append((cur.get("servo5_raw_us"), cur.get("servo6_raw_us")))
        time.sleep(0.3)
    out = {
        "released": released,
        "request_id": rid,
        "keep_pid": proc.pid,
        "last_pwm": last,
        "stable": stable,
        "production": {
            "brake_release": production().get("brake_release"),
            "stop_latch": production().get("stop_latch"),
            "web_brake": production().get("web_brake"),
        },
    }
    Path("/tmp/day43-reassert-release.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(out, ensure_ascii=False), flush=True)
    if not released:
        raise SystemExit("REASSERT_FAILED")


if __name__ == "__main__":
    main()
