#!/usr/bin/env python3
"""Read-only pre-restart check. Does not restart Owner or write files."""
import hashlib
import json
import subprocess
import urllib.request
from pathlib import Path

DROP = Path("/etc/systemd/system/ugv-hmi.service.d")
PROTECTED = DROP / "zzzzzzz-protected-hold.conf"
OVERLAY = DROP / "zzzzzzzz-nav-readback.conf"
EXPECTED_PROTECTED_SHA = "f67e042cc80e7ce55331f97411a11cf5ccb63ac5d052129fdb841e9a621cb2ab"
FORBIDDEN = (
    "--externalnav-tx",
    "--nav-bench-tx",
    "--nav-mission-tx",
    "--local-ekf-bench-action",
    "--export-pixhawk-params",
    "--local-position-interval-us",
    "--diagnostic-params",
    "--isolated-brake-cycle",
    "--first-motion-traction",
    "--web-arm-boot-id",
    "--navigation-hold-watchdog",
)
REQUIRED_HOLD = (
    "--externalnav-observe-only",
    "--observe-brake-pwm",
    "--brake-hold-only",
    "--functional-brake-boot-id current-hold-only",
    "--web-disarm-socket /run/ugv-pixhawk-control/backend.sock",
    "--inhibit-file /run/ugv-disarm-policy/inhibit",
)


def get(url):
    with urllib.request.urlopen(url, timeout=3) as response:
        return json.load(response)


def fail(reason):
    raise SystemExit("PRECHECK_FAIL " + reason)


pid = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "MainPID", "--value"], text=True
).strip()
cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode().strip()
dropins = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "DropInPaths", "--value"], text=True
).strip().split()
last_dropin = dropins[-1] if dropins else ""
protected_sha = hashlib.sha256(PROTECTED.read_bytes()).hexdigest()
nav = get("http://127.0.0.1:8084/api/externalnav")
align = get("http://127.0.0.1:8084/api/alignment-status")
diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
stop = get("http://127.0.0.1:8084/api/production-stop")
state = get("http://127.0.0.1:8084/api/state")
pwm = diag.get("brake_pwm") or {}
texts = [row.get("text") for row in (diag.get("statustext") or []) if row.get("text")]
s3 = [text for text in texts if text.startswith("S3SRC")]
report = {
    "pid": pid,
    "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
    "inhibit": Path("/run/ugv-disarm-policy/inhibit").is_file(),
    "last_dropin": last_dropin,
    "protected_sha": protected_sha,
    "overlay_present": OVERLAY.is_file(),
    "cmdline": cmdline,
    "tx_enabled": nav.get("tx_enabled"),
    "nav_bench_tx": nav.get("nav_bench_tx"),
    "sent": nav.get("sent"),
    "alignment_verified": align.get("alignment_verified"),
    "alignment_reason": align.get("reason"),
    "pixhawk_mode": state.get("pixhawk_mode"),
    "pixhawk_disarmed": state.get("pixhawk_disarmed"),
    "stop_latch": stop.get("stop_latch"),
    "movement_allowed": stop.get("movement_allowed"),
    "drive_control_activated": stop.get("drive_control_activated"),
    "pwm5": pwm.get("servo5_raw_us"),
    "pwm6": pwm.get("servo6_raw_us"),
    "brake_command": pwm.get("brake_command"),
    "param_names": sorted((diag.get("parameters") or {})),
    "ekf_origin_key": "ekf_origin" in diag,
    "s3src": s3[-1:] ,
}
print(json.dumps(report, indent=2, ensure_ascii=False))
if last_dropin != str(PROTECTED):
    fail("last drop-in must be zzzzzzz-protected-hold.conf")
if protected_sha != EXPECTED_PROTECTED_SHA:
    fail("zzzzzzz-protected-hold.conf hash changed")
if OVERLAY.is_file():
    fail("overlay already present")
if "--navigation-readback" in cmdline:
    fail("Owner already has navigation-readback")
for token in REQUIRED_HOLD:
    if token not in cmdline:
        fail("missing " + token)
for token in FORBIDDEN:
    if token in cmdline:
        fail("forbidden live arg " + token)
if nav.get("tx_enabled") is not False or nav.get("sent") != 0 or nav.get("nav_bench_tx"):
    fail("TX not idle")
if align.get("alignment_verified") is not False or align.get("reason") != "RECORD_BOOT_MISMATCH":
    fail("alignment gate changed")
if state.get("pixhawk_mode") != 4 or state.get("pixhawk_disarmed") is not True:
    fail("not HOLD DISARMED")
if not stop.get("stop_latch") or stop.get("movement_allowed") or stop.get("drive_control_activated"):
    fail("STOP/movement gate")
if pwm.get("servo5_raw_us") != 999 or pwm.get("servo6_raw_us") != 999:
    fail("PWM not 999/999")
if not Path("/run/ugv-disarm-policy/inhibit").is_file():
    fail("inhibit missing")
print("PRECHECK_OK")
