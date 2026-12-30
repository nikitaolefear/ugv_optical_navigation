#!/usr/bin/env python3
"""Check pending origin/src2 ExecStart after daemon-reload. Does not restart Owner."""
import hashlib
import subprocess
import sys
from pathlib import Path

ACTION = sys.argv[1] if len(sys.argv) > 1 else ""
if ACTION not in ("origin", "src2"):
    raise SystemExit("usage: op_pending_ekf.py origin|src2")

DROP = Path("/etc/systemd/system/ugv-hmi.service.d")
PROTECTED = DROP / "zzzzzzz-protected-hold.conf"
OVERLAY = DROP / "zzzzzzzz-local-ekf-origin.conf"
EXPECTED_PROTECTED_SHA = "f67e042cc80e7ce55331f97411a11cf5ccb63ac5d052129fdb841e9a621cb2ab"
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
FORBIDDEN = (
    "--externalnav-tx",
    "--nav-bench-tx",
    "--nav-mission-tx",
    "--export-pixhawk-params",
    "--local-position-interval-us",
    "--diagnostic-params",
    "--isolated-brake-cycle",
    "--first-motion-traction",
    "--web-arm-boot-id",
    "--navigation-hold-watchdog",
    "--functional-brake-boot-id current-hold-only",
    "--local-ekf-bench-action home",
)
REQUIRED = (
    "--externalnav-observe-only",
    "--observe-brake-pwm",
    "--brake-hold-only",
    f"--functional-brake-boot-id {BOOT}",
    "--web-disarm-socket /run/ugv-pixhawk-control/backend.sock",
    "--inhibit-file /run/ugv-disarm-policy/inhibit",
    "--navigation-readback",
    f"--local-ekf-bench-action {ACTION}",
    "--journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl",
    "--web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3",
)


def fail(reason):
    raise SystemExit("PENDING_FAIL " + reason)


dropins = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "DropInPaths", "--value"], text=True
).strip().split()
execstart = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "ExecStart", "--value"], text=True
).strip()
pid = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "MainPID", "--value"], text=True
).strip()
print("PID_STILL", pid)
print("BOOT", BOOT)
print("LAST_DROPIN", dropins[-1] if dropins else "")
print("EXECSTART", execstart)
print("MOTION_ADMIT", Path("/run/ugv-day44/motion-admit.json").is_file())
if Path("/run/ugv-day44/motion-admit.json").is_file():
    fail("motion-admit.json must stay absent")
if not OVERLAY.is_file():
    fail("overlay missing")
if dropins[-1] != str(OVERLAY):
    fail("overlay is not the last drop-in")
if hashlib.sha256(PROTECTED.read_bytes()).hexdigest() != EXPECTED_PROTECTED_SHA:
    fail("protected drop-in changed")
for token in REQUIRED:
    if token not in execstart:
        fail("pending ExecStart missing " + token)
for token in FORBIDDEN:
    if token in execstart:
        fail("pending ExecStart has " + token)
other = "src2" if ACTION == "origin" else "origin"
if f"--local-ekf-bench-action {other}" in execstart:
    fail("pending ExecStart has wrong local EKF action")
print("PENDING_OK")
