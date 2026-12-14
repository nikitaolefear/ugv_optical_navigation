#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path

print("KEEP_LOG")
p = Path("/tmp/day43-keep-lease.log")
if p.exists():
    print(p.read_text(errors="ignore")[-2000:])
else:
    print("missing")

with urllib.request.urlopen("http://127.0.0.1:8084/api/owner-diagnostics", timeout=5) as r:
    d = json.loads(r.read().decode() or "{}")
params = d.get("parameters") or {}
for k in ("UGVB_SERVICE", "UGVB_APPLY_ONLY", "UGVB_STEP", "UGVB_CH_APPLY", "UGVB_CH_RELEASE"):
    print(k, (params.get(k) or {}).get("value"))
print("PWM", d.get("brake_pwm"))
texts = [t.get("text") for t in (d.get("statustext") or [])[-20:]]
print("STATUSTEXT")
for t in texts:
    print(" ", t)

with urllib.request.urlopen("http://127.0.0.1:8084/api/production-stop", timeout=5) as r:
    prod = json.loads(r.read().decode() or "{}")
print("prod", prod.get("brake_release"), prod.get("brake_fault"), prod.get("web_brake"))
print("keep_pid_file", Path("/tmp/day43-keep-lease.pid").read_text().strip() if Path("/tmp/day43-keep-lease.pid").exists() else None)
