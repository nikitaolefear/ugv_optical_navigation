#!/usr/bin/env python3
"""Probe SERVICE enter on current profile + dump prearm-related diagnostics."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

PORT = 8084


def http(path, *, method="GET", body=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
        method = "POST"
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}", data=data, headers=headers, method=method
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.load(resp)


def main():
    out = {
        "service_before": http("/api/service/status"),
        "stop": http("/api/production-stop"),
        "diag": {},
        "enter": None,
        "mt": None,
        "exit": None,
    }
    diag = http("/api/owner-diagnostics")
    # keep only useful slices
    out["diag"] = {
        "statustext_tail": (diag.get("statustext") or [])[-15:],
        "sys_status": diag.get("sys_status"),
        "rc": {
            k: (diag.get("rc") or {}).get(k)
            for k in ("age_s", "rssi", "channels")
        },
        "parameters_arming": {
            k: v
            for k, v in (diag.get("parameters") or {}).items()
            if "ARM" in k.upper() or "SAFETY" in k.upper() or "BRD_SAFETY" in k.upper()
        },
        "firmware": diag.get("firmware"),
    }
    # Try SERVICE enter (may fail on HOLD-only)
    try:
        out["enter"] = http(
            "/api/service/enter",
            body={"actor_id": 44, "actor": "day44-arm-diag", "request_id": "arm-diag-1"},
        )
    except Exception as exc:
        out["enter"] = {"error": type(exc).__name__, "detail": str(exc)}
    out["service_after_enter"] = http("/api/service/status")
    # If entered, try a tiny MT to provoke Motor Test STATUSTEXT (5%/1s)
    if out["service_after_enter"].get("service_mode") is True:
        try:
            out["mt"] = http(
                "/api/bench/motor-test",
                body={"motor": "C", "throttle_pct": 5, "duration_s": 1},
            )
        except Exception as exc:
            out["mt"] = {"error": type(exc).__name__, "detail": str(exc)}
        import time

        time.sleep(2.5)
        diag2 = http("/api/owner-diagnostics")
        out["statustext_after_mt"] = (diag2.get("statustext") or [])[-30:]
        out["armed_after"] = http("/api/service/telemetry").get("armed")
        out["mt_status"] = http("/api/bench/motor-test/status")
        try:
            out["exit"] = http(
                "/api/service/exit",
                body={"actor_id": 44, "actor": "day44-arm-diag", "request_id": "arm-diag-exit"},
            )
        except Exception as exc:
            out["exit"] = {"error": type(exc).__name__, "detail": str(exc)}
    Path("/tmp/day44-mt-journal/try_service_prearm.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, default=str) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
