#!/usr/bin/env python3
from pathlib import Path

paths = [
    Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py"),
]
needle = "                _rx['latched_ack_209'] = None\n"
insert = (
    "                _rx['latched_ack_209'] = None\n"
    "                _rx['statustext_seen'].clear()\n"
)
for hr in paths:
    text = hr.read_text(encoding="utf-8")
    if "_rx['statustext_seen'].clear()" in text:
        print("already", hr)
        continue
    if needle not in text:
        raise SystemExit(f"needle missing in {hr}")
    # need root to write — try; if fail, write candidate copy
    new = text.replace(needle, insert, 1)
    try:
        hr.write_text(new, encoding="utf-8")
        print("patched", hr)
    except PermissionError:
        out = Path("/tmp/day44-mt-journal/hold_runner.clear_statustext.py")
        out.write_text(new, encoding="utf-8")
        print("NEED_SUDO", out)
