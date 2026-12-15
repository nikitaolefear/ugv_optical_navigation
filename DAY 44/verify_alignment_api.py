#!/usr/bin/env python3
import json
import urllib.request


def http(path):
    with urllib.request.urlopen(f"http://127.0.0.1:8084{path}", timeout=5) as resp:
        return json.load(resp)


align = http("/api/alignment-status")
nav = http("/api/externalnav")
print(json.dumps({
    "alignment": align,
    "nav": {
        "alignment_verified": nav.get("alignment_verified"),
        "marker": nav.get("marker"),
        "reason": nav.get("reason"),
        "pose_fresh": nav.get("pose_fresh"),
        "tx_enabled": nav.get("tx_enabled"),
        "sent": nav.get("sent"),
    },
}, indent=2))
