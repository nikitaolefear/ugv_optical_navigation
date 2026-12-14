#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path

with urllib.request.urlopen("http://127.0.0.1:8084/api/owner-diagnostics", timeout=5) as r:
    d = json.loads(r.read().decode() or "{}")
p = d.get("brake_pwm") or {}
print("PWM", p.get("servo5_raw_us"), p.get("servo6_raw_us"), p.get("brake_command"))
with urllib.request.urlopen("http://127.0.0.1:8084/api/production-stop", timeout=5) as r:
    prod = json.loads(r.read().decode() or "{}")
print("phase", prod.get("brake_release"), "stop_latch", prod.get("stop_latch"))
print("keep_pid", Path("/tmp/day43-keep-lease.pid").read_text().strip())
print(Path("/var/lib/ugv-day43-service3-lua/install-meta.json").read_text())
