#!/usr/bin/env python3
"""Fetch Lua from FC via FTP and dump recent STATUSTEXT for scripting errors."""
from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
OUT = Path("/tmp/day43-lua-runtime-probe.json")
LOCAL = Path("/tmp/day43-fc-ugv_brake.lua")


def http_get(url):
    with urllib.request.urlopen(url, timeout=8) as r:
        return json.loads(r.read().decode() or "{}")


def main():
    # Need Owner stopped for exclusive serial — try diagnostics first while Owner up.
    diag = http_get("http://127.0.0.1:8084/api/owner-diagnostics")
    texts = [t for t in (diag.get("statustext") or []) if isinstance(t, dict)]
    recent = [t.get("text") for t in texts[-80:] if t.get("text")]
    keywords = (
        "Lua",
        "Script",
        "UGVB",
        "Invalid",
        "Configure",
        "Error",
        "error",
        "assert",
        "WEB_MANUAL",
        "stopped",
        "restart",
    )
    filtered = [t for t in recent if any(k in t for k in keywords)]
    result = {
        "owner_up": True,
        "filtered_texts": filtered,
        "recent_tail": recent[-20:],
        "params": {
            k: (diag.get("parameters") or {}).get(k)
            for k in (
                "UGVB_SERVICE",
                "UGVB_APPLY_ONLY",
                "UGVB_LINK",
                "UGVB_STEP",
                "UGVB_L_APPLY",
                "UGVB_L_RELEASE",
                "UGVB_R_APPLY",
                "UGVB_R_RELEASE",
                "SCR_ENABLE",
                "SCR_HEAP_SIZE",
            )
        },
    }
    # Compare candidate hash if present
    cand = Path("/tmp/day43-service-mode/ugv_brake_service3.lua")
    if cand.is_file():
        result["candidate_sha256"] = hashlib.sha256(cand.read_bytes()).hexdigest()
        result["candidate_bytes"] = cand.stat().st_size
    meta = Path("/var/lib/ugv-day43-service-mode/install-meta.json")
    if meta.is_file():
        result["install_meta"] = json.loads(meta.read_text(encoding="utf-8"))
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
