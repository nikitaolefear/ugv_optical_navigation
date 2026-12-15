#!/usr/bin/env python3
"""Pull telemetry slices that often explain PREARM_CHECK unhealthy."""
from __future__ import annotations

import json
import urllib.request


def http(path, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return json.load(r)


def main():
    diag = http("/api/owner-diagnostics")
    tel8082 = None
    try:
        with urllib.request.urlopen("http://127.0.0.1:8082/api/telemetry", timeout=5) as r:
            tel8082 = json.load(r)
    except Exception as exc:
        tel8082 = {"error": str(exc)}
    nav = http("/api/externalnav")
    out = {
        "nav": {
            k: nav.get(k)
            for k in (
                "tx_enabled",
                "pose_fresh",
                "alignment_verified",
                "marker",
                "reason",
                "sent",
            )
        },
        "attitude": diag.get("attitude"),
        "rc_age": (diag.get("rc") or {}).get("age_s"),
        "rc_rssi": (diag.get("rc") or {}).get("rssi"),
        "sys_status": diag.get("sys_status"),
        "firmware": diag.get("firmware"),
        "params_keys": sorted((diag.get("parameters") or {}).keys())[:80],
        "tel8082_keys": list(tel8082.keys()) if isinstance(tel8082, dict) else None,
        "tel8082_ekf": (tel8082 or {}).get("ekf") if isinstance(tel8082, dict) else None,
        "tel8082_armed": (tel8082 or {}).get("armed") if isinstance(tel8082, dict) else None,
        "tel8082_flight_mode": (tel8082 or {}).get("flight_mode")
        if isinstance(tel8082, dict)
        else None,
        "statustext_non_s3": [
            t
            for t in (diag.get("statustext") or [])
            if not str(t.get("text") or "").startswith("S3SRC")
        ][-20:],
    }
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
