#!/usr/bin/env python3
from __future__ import annotations

import json
import os
from pathlib import Path


def main():
    hits = []
    for root in ("/home/ugvs2", "/var/lib", "/opt"):
        for dp, dns, fns in os.walk(root):
            base = os.path.basename(dp)
            if base in ("scripts", "modules", "APM") or "lua" in base.lower() or "mavftp" in base.lower() or "attestation" in base.lower():
                for fn in fns:
                    low = fn.lower()
                    if fn.endswith((".lua", ".json", ".txt", ".md")) and any(
                        x in low for x in ("brake", "web_manual", "arbiter", "inventory", "attestation", "script")
                    ):
                        hits.append(os.path.join(dp, fn))
            depth = dp.count(os.sep) - root.count(os.sep)
            if depth > 4:
                dns[:] = [d for d in dns if d not in ("node_modules", ".git", "__pycache__", "venv", ".cache")]
    print("HITS", len(hits))
    for h in sorted(hits)[:80]:
        print(h)

    hr = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
    text = hr.read_text(errors="ignore")
    print("HAS_BENCH_MT", "bench_motor_test" in text)
    print("HAS_STOP_RESET_LINE", "STOP_RESET" in text)
    for i, line in enumerate(text.splitlines(), 1):
        if "STOP_RESET" in line or "brake_hold_only" in line and "STOP" in line:
            print(f"HR{i}:{line}")

    srv = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/server.py")
    st = srv.read_text(errors="ignore")
    print("SRV_BENCH", "/api/bench" in st)
    for i, line in enumerate(st.splitlines(), 1):
        if "reset" in line.lower() or "STOP" in line or "bench" in line.lower():
            if i < 200 or "bench" in line.lower() or "reset" in line.lower():
                print(f"SRV{i}:{line}")

    # How does gateway expose STOP RESET?
    for p in Path("/var/lib/ugv-day30-4e59f5a/payload").rglob("*reset*"):
        if p.suffix in (".py", ".js", ".ts", ".md"):
            print("RESET_FILE", p)
    for p in Path("/var/lib/ugv-pixhawk").glob("*") if Path("/var/lib/ugv-pixhawk").exists() else []:
        print("PIX", p)

    # nginx stop/reset routes
    ng = Path("/etc/nginx/conf.d/ugv-hmi.conf")
    if ng.exists():
        for i, line in enumerate(ng.read_text(errors="ignore").splitlines(), 1):
            if "reset" in line.lower() or "brake" in line.lower() or "stop" in line.lower():
                print(f"NG{i}:{line}")


if __name__ == "__main__":
    main()
