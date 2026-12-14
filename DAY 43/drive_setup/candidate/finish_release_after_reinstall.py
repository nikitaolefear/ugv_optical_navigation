#!/usr/bin/env python3
"""Wait for WEB MANUAL ready after reinstall, then RELEASE + KEEP."""
from __future__ import annotations

import json
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def main():
    # ensure params
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        print("PARAM", name, http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value}))
        time.sleep(1.0)
    # wait param readback
    for _ in range(30):
        d = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
        params = d.get("parameters") or {}
        svc = (params.get("UGVB_SERVICE") or {}).get("value")
        ao = (params.get("UGVB_APPLY_ONLY") or {}).get("value")
        opts = (params.get("RC_OPTIONS") or {}).get("value")
        print("readback", svc, ao, opts, flush=True)
        if svc == 3.0 and ao == 0.0 and opts is not None and int(opts) & 2:
            break
        time.sleep(0.5)
    # APPLY to clear BENCH_STOP if needed
    print("APPLY", http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())}))
    time.sleep(1.0)
    ready = False
    snap = None
    for i in range(60):
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        snap = {"phase": prod.get("brake_release"), "web": prod.get("web_brake"), "fault": prod.get("brake_fault")}
        print("wait", i, snap["phase"], (snap["web"] or {}).get("ready_blocker"), (snap["web"] or {}).get("release_blocker"), flush=True)
        wb = snap["web"] or {}
        if snap["phase"] == "BENCH_READY" and not wb.get("release_blocker") and wb.get("mode") == "WEB_MANUAL":
            ready = True
            break
        time.sleep(0.5)
    if not ready:
        raise SystemExit(f"NOT_READY:{snap}")
    rid = str(uuid.uuid4())
    rel = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    print("RELEASE", rel, flush=True)
    helper = Path("/tmp/day43-keep-lease.py")
    helper.write_text(
        f"""#!/usr/bin/env python3
import json, time, urllib.request
RID={rid!r}
while True:
    body=json.dumps({{"request_id": RID, "actor_id": 43, "actor": "day43-bench"}}).encode()
    req=urllib.request.Request("http://127.0.0.1:8084/api/bench/brakes/keep", data=body, method="POST")
    req.add_header("Content-Type","application/json")
    try:
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:
        pass
    time.sleep(0.2)
""",
        encoding="utf-8",
    )
    log = open("/tmp/day43-keep-lease.log", "w")
    proc = subprocess.Popen(["/usr/bin/python3", str(helper)], stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    Path("/tmp/day43-keep-lease.pid").write_text(str(proc.pid), encoding="ascii")
    samples = []
    released = False
    for _ in range(50):
        pwm = (http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {})
        samples.append((pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us"), pwm.get("brake_command")))
        print("PWM", samples[-1], flush=True)
        if samples[-1][0] not in (None, 999) and samples[-1][1] not in (None, 999):
            released = True
            # collect a few more for stability
            for _ in range(8):
                time.sleep(0.3)
                pwm = (http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {})
                samples.append((pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us"), pwm.get("brake_command")))
                print("PWM_HOLD", samples[-1], flush=True)
            break
        time.sleep(0.25)
    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    out = {
        "released": released,
        "samples": samples[-12:],
        "keep_pid": proc.pid,
        "request_id": rid,
        "phase": prod.get("brake_release"),
        "stop_latch": prod.get("stop_latch"),
    }
    Path("/tmp/day43-finish-release.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False), flush=True)
    if not released:
        raise SystemExit("RELEASE_PWM_FAILED")


if __name__ == "__main__":
    main()
