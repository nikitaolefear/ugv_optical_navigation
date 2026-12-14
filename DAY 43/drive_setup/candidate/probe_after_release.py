#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path


def get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read().decode() or "{}")


d = get("http://127.0.0.1:8084/api/owner-diagnostics")
print("PWM", d.get("brake_pwm"))
print("PARAMS UGVB", {k: (d.get("parameters") or {}).get(k) for k in (
    "UGVB_SERVICE", "UGVB_APPLY_ONLY", "SCR_ENABLE", "UGVB_LINK")})
texts = d.get("statustext") or []
print("STATUSTEXT recent:")
for t in texts[-40:]:
    print(" ", t.get("severity"), t.get("text"), "age", round(float(t.get("age_s") or -1), 2))

prod = get("http://127.0.0.1:8084/api/production-stop")
print("PROD phase", prod.get("brake_release"), "fault", prod.get("brake_fault"))
print("web", prod.get("web_brake"))
print("stop_latch", prod.get("stop_latch"))

# result file
p = Path("/tmp/day43-stop-clear-release.json")
if p.exists():
    r = json.loads(p.read_text())
    print("RESULT blocker", r.get("blocker"))
    print("hold_rx step", [s for s in r.get("steps", []) if "hold_rx" in s][:2])
