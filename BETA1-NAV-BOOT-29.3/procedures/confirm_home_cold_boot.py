#!/usr/bin/env python3
"""Confirm HOME against origin 45/15/0 after a cold start. GET only.

Does not send SET_HOME, origin, SRC2, ARM, RELEASE, START, or TX.
If HOME does not match origin, the separately admitted
`--local-ekf-bench-action home` path remains the write procedure.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE / "payload" / "owner"))

from stop_latch_test.ekf_source_set import home_matches_origin, origin_raw_ok  # noqa: E402


def get(url):
    with urllib.request.urlopen(url, timeout=3) as resp:
        return json.load(resp)


def main() -> int:
    diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
    origin = diag.get("ekf_origin") or {}
    home = diag.get("home_position") or {}
    report = {
        "origin_confirmed": origin_raw_ok(origin),
        "home_confirmed": home_matches_origin(home, origin),
        "origin": origin,
        "home": home,
        "local_ekf_setup": diag.get("local_ekf_setup"),
        "wrote_home": False,
        "tx_unchanged": True,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    if not report["origin_confirmed"]:
        print("HOME_WAIT_ORIGIN")
        return 2
    if not report["home_confirmed"]:
        print("HOME_MISMATCH")
        print("NEXT admitted --local-ekf-bench-action home")
        return 2
    print("HOME_CONFIRMED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
