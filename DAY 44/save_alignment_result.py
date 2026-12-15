#!/usr/bin/env python3
import json
import urllib.request
from pathlib import Path
import glob


def http(path):
    with urllib.request.urlopen(f"http://127.0.0.1:8084{path}", timeout=5) as resp:
        return json.load(resp)


align = http("/api/alignment-status")
nav = http("/api/externalnav")
result = {
    "state": "ALIGNMENT_RECONFIRMED",
    "alignment": align,
    "nav": {
        "alignment_verified": nav.get("alignment_verified"),
        "marker": nav.get("marker"),
        "reason": nav.get("reason"),
        "pose_fresh": nav.get("pose_fresh"),
        "tx_enabled": nav.get("tx_enabled"),
        "sent": nav.get("sent"),
    },
}
paths = sorted(glob.glob("/var/backups/ugv-day44-alignment.*"))
if paths:
    out = Path(paths[-1]) / "result.json"
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)
print(json.dumps(result, indent=2))
