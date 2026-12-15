#!/usr/bin/env python3
import os
import subprocess
import tempfile
from pathlib import Path

DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
text = DROPIN.read_text(encoding="utf-8")
meta = DROPIN.stat()
if "--externalnav-tx" in text:
    text = text.replace("--externalnav-tx", "--externalnav-observe-only")
if "VESC_ISOLATED_WEB_MANUAL" in text:
    raise SystemExit("still has WEB MANUAL")
if "current-hold-only" not in text:
    raise SystemExit("missing current-hold-only")
if "--externalnav-observe-only" not in text:
    raise SystemExit("missing observe-only")
data = text.encode()
with tempfile.TemporaryDirectory(dir=str(DROPIN.parent)) as scratch:
    staged = Path(scratch) / DROPIN.name
    staged.write_bytes(data)
    os.chown(staged, meta.st_uid, meta.st_gid)
    os.chmod(staged, meta.st_mode & 0o777)
    os.replace(staged, DROPIN)
subprocess.check_call(["systemctl", "daemon-reload"], timeout=10)
subprocess.check_call(["systemctl", "restart", "ugv-hmi.service"], timeout=30)
print("HOLD_ONLY_OBSERVE_RESTORED")
print(DROPIN.read_text())
