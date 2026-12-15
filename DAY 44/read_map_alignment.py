#!/usr/bin/env python3
import json
from pathlib import Path

p = Path("/var/lib/ugv-day30-4e59f5a/payload/optical/marker_map.json")
data = json.loads(p.read_text(encoding="utf-8"))
print("map_path", p)
print("top_keys", sorted(data.keys()) if isinstance(data, dict) else type(data).__name__)
markers = data.get("markers", data)
if isinstance(markers, dict):
    for key in markers:
        if str(key) in ("23", "24", "25"):
            print("marker", key, json.dumps(markers[key], sort_keys=True))
elif isinstance(markers, list):
    for item in markers:
        if isinstance(item, dict) and str(item.get("id")) in ("23", "24", "25"):
            print("marker", json.dumps(item, sort_keys=True))
a = Path("/etc/ugv-externalnav/alignment-verified.json")
print("alignment", a.read_text(encoding="utf-8"))
print("boot", Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip())
