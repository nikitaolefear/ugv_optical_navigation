#!/usr/bin/env python3
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-production-traction-probe.json")


def try_get(url: str):
    try:
        with urllib.request.urlopen(url, timeout=4) as r:
            return r.status, json.loads(r.read().decode())
    except Exception as exc:  # noqa: BLE001
        return None, {"error": type(exc).__name__, "detail": str(exc)}


def main() -> None:
    urls = [
        "http://127.0.0.1:8084/api/owner-diagnostics",
        "http://127.0.0.1:8082/api/owner-diagnostics",
        "http://127.0.0.1:8084/api/bench/stop-reset-status",
        "http://127.0.0.1:5000/",
    ]
    apis = {}
    for u in urls:
        code, body = try_get(u)
        if isinstance(body, dict):
            slim = {
                k: body.get(k)
                for k in (
                    "movement_allowed",
                    "inhibit",
                    "stop_latch",
                    "armed",
                    "mode",
                    "apply_only",
                    "service",
                    "traction",
                    "blocking_reasons",
                    "ok",
                    "error",
                )
                if k in body
            }
            if not slim:
                slim = {"keys": sorted(body.keys())[:40]}
        else:
            slim = body
        apis[u] = {"http": code, "body": slim}

    # Inspect live attach site for admissions=
    hr = Path(
        "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py"
    ).read_text(encoding="utf-8", errors="replace")
    i = hr.find("attach_owner_traction")
    snip = hr[i : i + 500] if i >= 0 else ""
    out = {
        "apis": apis,
        "attach_snip": snip,
        "admissions_passed_in_attach": "admissions=" in snip,
        "note": "Empty admissions => milliduty stays 0 even if hold_only cleared",
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
