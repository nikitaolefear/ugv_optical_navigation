#!/usr/bin/env python3
import json
import time
import urllib.request
from pathlib import Path


def http(path):
    with urllib.request.urlopen(f"http://127.0.0.1:8084{path}", timeout=5) as r:
        return json.load(r)


for _ in range(25):
    try:
        status = http("/api/service/status")
        break
    except Exception:
        time.sleep(0.5)
else:
    raise SystemExit("owner down")

hr = Path(
    "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py"
).read_text(encoding="utf-8")
drop = Path(
    "/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf"
).read_text(encoding="utf-8")
nav = http("/api/externalnav")
time.sleep(1.0)
nav2 = http("/api/externalnav")
diag = http("/api/owner-diagnostics")
ss = diag.get("sys_status") or {}
health = int(ss.get("health") or 0)
texts = [
    t
    for t in (diag.get("statustext") or [])
    if "VisOdom" in str(t.get("text") or "") or "PreArm" in str(t.get("text") or "")
]
stop = http("/api/production-stop")
tel = http("/api/service/telemetry")
out = {
    "clear_patch": "statustext_seen'].clear()" in hr,
    "latched_ack": "latched_ack_209" in hr,
    "dropin_tx": "--externalnav-tx" in drop,
    "web_manual": "VESC_ISOLATED_WEB_MANUAL" in drop,
    "service_mode": status.get("service_mode"),
    "nav_tx": nav2.get("tx_enabled"),
    "sent_delta": int(nav2.get("sent") or 0) - int(nav.get("sent") or 0),
    "pose": nav2.get("reason"),
    "prearm_healthy": bool(health & (1 << 28)),
    "vision_healthy": bool(health & (1 << 7)),
    "visodom_texts": texts[-3:],
    "stop": stop.get("stop_latch"),
    "movement": stop.get("movement_allowed"),
    "armed": tel.get("armed"),
}
Path("/home/ugvs2/.local/state/ugv-hmi/verify-after-restart.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(json.dumps(out, indent=2, ensure_ascii=False))
