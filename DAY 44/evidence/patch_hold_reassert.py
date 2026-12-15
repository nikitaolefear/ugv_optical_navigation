#!/usr/bin/env python3
from pathlib import Path

hr = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
text = hr.read_text(encoding="utf-8")
if "Re-assert MT permit after KEEP flood" in text:
    print("already")
    raise SystemExit(0)
idx = text.find("_svc.tick_release_keep()")
if idx < 0:
    raise SystemExit("KEEP not found")
needle = "            if _prev is not None:\n                _prev(fd)\n"
pos = text.find(needle, idx)
if pos < 0:
    raise SystemExit("prev not found")
insert = (
    needle
    + "            # Re-assert MT permit after KEEP flood.\n"
    + "            _svc.tick(fd, encoder)\n"
)
hr.write_text(text[:pos] + insert + text[pos + len(needle) :], encoding="utf-8")
print("patched")
