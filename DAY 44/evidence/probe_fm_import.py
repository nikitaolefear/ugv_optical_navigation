#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

hr = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
text = hr.read_text(encoding="utf-8", errors="replace")
# extract context around first_motion_traction
idx = text.find("first_motion_traction")
snips = []
start = 0
while True:
    i = text.find("first_motion_traction", start)
    if i < 0:
        break
    snips.append(text[max(0, i - 200) : i + 250])
    start = i + 1
    if len(snips) >= 5:
        break

# PYTHONPATH / drop-in search
payload = Path("/var/lib/ugv-day30-4e59f5a/payload")
found = []
for p in payload.rglob("*.py"):
    if "owner_wiring" in p.name or "traction" in p.name.lower() or "first_motion" in str(p).lower():
        found.append(str(p))

out = {
    "snips": snips,
    "related_py": found[:40],
    "sys_path_hint": "WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner",
}
Path("/home/ugvs2/.local/state/ugv-hmi/day44-fm-import.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
print("snips", len(snips), "related", len(found))
for s in snips[:3]:
    print("---")
    print(s)
