#!/usr/bin/env python3
"""Enable service if needed, wait READY, print WEB_MANUAL receipts and try RELEASE."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def ensure_service():
    dropin = f"""# DAY43 WEB MANUAL
[Service]
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner \\
  --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl \\
  --web-disarm-socket /run/ugv-pixhawk-control/backend.sock \\
  --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 \\
  --web-disarm-client-uid ${{UGV_GATEWAY_UID}} \\
  --web-disarm-client-gid ${{UGV_OWNER_RPC_GID}} \\
  --inhibit-file /run/ugv-disarm-policy/inhibit \\
  --externalnav-observe-only \\
  --observe-brake-pwm \\
  --brake-hold-only \\
  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\
  --functional-brake-boot-id {BOOT}
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
"""
    cur = DROPIN.read_text() if DROPIN.exists() else ""
    if "VESC_ISOLATED_WEB_MANUAL" not in cur:
        DROPIN.write_text(dropin, encoding="utf-8")
        os.chmod(DROPIN, 0o644)
        subprocess.check_call(["systemctl", "daemon-reload"])
        subprocess.check_call(["systemctl", "restart", "ugv-hmi.service"])
        time.sleep(4)


def main():
    ensure_service()
    for _ in range(20):
        try:
            http("GET", "http://127.0.0.1:8084/api/production-stop")
            break
        except Exception:
            time.sleep(0.5)
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        print("PS", name, http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value}))
        time.sleep(0.8)
    print("RESTART", http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {}))
    time.sleep(3)
    print("APPLY", http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())}))
    for i in range(40):
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
        texts = [t.get("text") for t in (diag.get("statustext") or [])[-12:]]
        web = [t for t in texts if t and "WEB_MANUAL" in t]
        pwm = diag.get("brake_pwm") or {}
        print(
            i,
            prod.get("brake_release"),
            (prod.get("web_brake") or {}).get("ready_blocker"),
            (prod.get("web_brake") or {}).get("release_blocker"),
            "WEB",
            len(web),
            web[-1] if web else None,
            pwm.get("servo5_raw_us"),
            pwm.get("servo6_raw_us"),
            flush=True,
        )
        if prod.get("brake_release") == "BENCH_READY" and not (prod.get("web_brake") or {}).get("release_blocker"):
            if i >= 6:  # linger in READY so HOLD auth is fresh
                break
        time.sleep(0.5)
    rid = str(uuid.uuid4())
    print("RELEASE", http("POST", "http://127.0.0.1:8084/api/bench/brakes/release", {"request_id": rid, "confirmed": True}))
    # keep inline briefly
    for i in range(25):
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/keep", {"request_id": rid, "actor_id": 43, "actor": "day43-bench"})
        diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
        pwm = diag.get("brake_pwm") or {}
        texts = [t.get("text") for t in (diag.get("statustext") or [])[-8:]]
        print("K", i, pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us"), pwm.get("brake_command"), texts[-3:], flush=True)
        time.sleep(0.2)


if __name__ == "__main__":
    main()
