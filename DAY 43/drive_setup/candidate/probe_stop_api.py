#!/usr/bin/env python3
from pathlib import Path
import re

# Find STOP_RESET HTTP / socket callers
roots = [
    Path("/var/lib/ugv-day30-4e59f5a/payload"),
    Path("/opt/ugv-disarm"),
]
for root in roots:
    if not root.exists():
        continue
    for p in root.rglob("*"):
        if p.suffix not in {".py", ".js", ".mjs", ".ts", ".html"}:
            continue
        try:
            txt = p.read_text(errors="ignore")
        except Exception:
            continue
        if "STOP_RESET" in txt or "stop/reset" in txt or "brakes/reset" in txt:
            print("FILE", p)
            for i, line in enumerate(txt.splitlines(), 1):
                if re.search(r"STOP_RESET|stop/reset|brakes/reset|stop_reset", line):
                    print(f"  {i}:{line.strip()[:160]}")

print("--- hardwired ---")
print(Path("/var/lib/ugv-day30-4e59f5a/payload/production_stop/hardwired_interlock.py").read_text())
