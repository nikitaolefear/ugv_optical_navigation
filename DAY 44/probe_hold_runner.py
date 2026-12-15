#!/usr/bin/env python3
import hashlib
import subprocess
from pathlib import Path

p = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
data = p.read_bytes()
print("sha256", hashlib.sha256(data).hexdigest())
print("size", len(data))
print("auto_hold_guard", b"if auto_hold:" in data)
print("isolated_guard", b"if args.isolated_brake_cycle != 'VESC_ISOLATED_WEB_MANUAL':" in data)
print("sudo", subprocess.call(["sudo", "-n", "true"]))
