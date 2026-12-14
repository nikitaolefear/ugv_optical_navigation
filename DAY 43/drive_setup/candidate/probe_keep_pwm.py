#!/usr/bin/env python3
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path


def get(url):
    return json.load(urllib.request.urlopen(url, timeout=5))


for i in range(8):
    d = get("http://127.0.0.1:8084/api/owner-diagnostics")
    bp = d.get("brake_pwm") or {}
    prod = get("http://127.0.0.1:8084/api/production-stop")
    texts = [
        t.get("text")
        for t in (d.get("statustext") or [])[-8:]
        if isinstance(t, dict) and t.get("text")
    ]
    print(
        i,
        bp.get("servo5_raw_us"),
        bp.get("servo6_raw_us"),
        bp.get("brake_command"),
        prod.get("brake_release"),
        [t for t in texts if "UGVB_" in t or "WEB" in t],
    )
    time.sleep(0.5)

pid = Path("/tmp/day43-keep-lease.pid").read_text().strip()
print("KEEP_PID", pid, "alive", Path(f"/proc/{pid}").exists())
meta = Path("/var/lib/ugv-day43-service3-lua/install-meta.json")
print("META", meta.read_text() if meta.exists() else "no-meta")
b = Path("/var/lib/ugv-day43-service3-lua/pixhawk-original.lua")
print("BACKUP", b.exists(), hashlib.sha256(b.read_bytes()).hexdigest() if b.exists() else None)
c = Path("/tmp/day43-lua-service3/ugv_brake_service3.lua")
print("CAND", hashlib.sha256(c.read_bytes()).hexdigest())
print("DIR", sorted(p.name for p in Path("/var/lib/ugv-day43-service3-lua").iterdir()))
rb = Path("/var/lib/ugv-day43-service3-lua/remote-backup-name.txt")
print("REMOTE_BAK", rb.read_text().strip() if rb.exists() else None)
result = Path("/tmp/day43-finish-hold-auth.json")
print("FINISH", result.read_text() if result.exists() else None)
