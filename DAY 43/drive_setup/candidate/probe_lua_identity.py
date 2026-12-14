#!/usr/bin/env python3
from __future__ import annotations

import json
import urllib.request
from pathlib import Path


def main():
    # owner diagnostics statustext
    with urllib.request.urlopen("http://127.0.0.1:8084/api/owner-diagnostics", timeout=5) as r:
        d = json.loads(r.read().decode() or "{}")
    st = d.get("statustext")
    print("STATUSTEXT_TYPE", type(st).__name__)
    if isinstance(st, list):
        for row in st[-40:]:
            print("ST", row)
    elif isinstance(st, dict):
        print(json.dumps(st, ensure_ascii=False)[:2000])
    else:
        print("ST_RAW", st)

    for bak in (
        Path("/home/ugvs2/UGV_PAUSE_20261124_162733/runtime_backups/lua-backup.oJ9RGG/ugv_brake.lua"),
        Path("/home/ugvs2/ugv_optical_navigation/lua-backup.oJ9RGG/ugv_brake.lua"),
        Path("/home/ugvs2/day30-web-ready-fix/pre-backup"),
    ):
        if bak.is_file():
            t = bak.read_text(errors="ignore")
            print("BAK", bak)
            print("  service3", "service == 3" in t or "UGVB_SERVICE\") ~= 3" in t)
            print("  UGVWEBMAN1", "UGVWEBMAN1" in t)
            print("  cutoff_latched", "cutoff_latched" in t)
            print("  UGVSTOPC1", "UGVSTOPC1" in t)
            print("  web_manual_update", "web_manual_update" in t)
        elif bak.is_dir():
            print("DIR", bak, list(bak.glob("*"))[:20])

    # How gateway invokes STOP_RESET
    roots = [
        Path("/var/lib/ugv-day30-4e59f5a/payload"),
        Path("/opt/ugv-disarm"),
    ]
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*.py"):
            try:
                txt = p.read_text(errors="ignore")
            except Exception:
                continue
            if "STOP_RESET" in txt or "stop-reset" in txt or "stop_reset" in txt:
                print("CODE", p)
                for i, line in enumerate(txt.splitlines(), 1):
                    if "STOP_RESET" in line or "stop-reset" in line or "stop_reset" in line:
                        print(f"  {i}:{line.strip()}")


if __name__ == "__main__":
    main()
