#!/usr/bin/env python3
from pathlib import Path
t = Path("/var/lib/ugv-day30-4e59f5a/payload/production_stop/owner_bridge.py").read_text()
for i, l in enumerate(t.splitlines(), 1):
    if "UUID" in l or "def web_brake" in l or "def status" in l or "def reset" in l:
        print(f"{i}:{l}")
