#!/usr/bin/env python3
"""Protected-state check after origin or src2 restart. GET only.

WAIT_SAFE_OWNER is an in-progress state. SRC2 becomes eligible only after
EK3_SRC2_* arrive from the 1 Hz navigation-readback queue (~39 s). Do not
treat a 20 s sample as the terminal result.
"""
import hashlib
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ACTION = sys.argv[1] if len(sys.argv) > 1 else ""
if ACTION not in ("origin", "src2"):
    raise SystemExit("usage: op_window_postcheck.py origin|src2")

DROP = Path("/etc/systemd/system/ugv-hmi.service.d")
PROTECTED = DROP / "zzzzzzz-protected-hold.conf"
OVERLAY = DROP / "zzzzzzzz-local-ekf-origin.conf"
EXPECTED_PROTECTED_SHA = "f67e042cc80e7ce55331f97411a11cf5ccb63ac5d052129fdb841e9a621cb2ab"
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
WAIT_S = 90
IN_PROGRESS = (
    "WAIT_SAFE_OWNER",
    "PROBING_ORIGIN",
    "WAIT_ID49",
    "SRC2_ORIGIN_CONFIRMED",
    "WAIT_SRC2_ACK",
    "WAIT_SRC2_READBACK",
)
S3SRC_RE = __import__("re").compile(r"^S3SRC1 ([012]) ([0-9]+)$")


def parse_s3src(text):
    match = S3SRC_RE.fullmatch(str(text).strip())
    if match is None:
        return None
    return {"index": int(match.group(1)), "fc_ms": int(match.group(2)), "text": str(text).strip()}


def latest_src2(texts):
    latest = None
    for text in texts:
        parsed = parse_s3src(text)
        if parsed is not None:
            latest = parsed
    return latest
SRC2_READY = {
    "AHRS_EKF_TYPE": 3.0,
    "EK3_ENABLE": 1.0,
    "EK3_SRC2_POSXY": 6.0,
    "EK3_SRC2_YAW": 6.0,
}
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
)
REQUIRED = (
    "--externalnav-observe-only",
    "--observe-brake-pwm",
    "--brake-hold-only",
    f"--functional-brake-boot-id {BOOT}",
    "--navigation-readback",
    f"--local-ekf-bench-action {ACTION}",
)


def get(url):
    with urllib.request.urlopen(url, timeout=3) as response:
        return json.load(response)


def fail(reason):
    raise SystemExit("WINDOW_POSTCHECK_FAIL " + reason)


def param_value(params, name):
    row = params.get(name) or {}
    return row.get("value")


def origin_ok(origin):
    return (
        origin.get("latitude_deg") == 45
        and origin.get("longitude_deg") == 15
        and origin.get("altitude_msl_m") == 0
    )


def src2_params_ready(params):
    return all(param_value(params, name) == value for name, value in SRC2_READY.items())


def missing_src2(params):
    missing = {}
    for name, value in SRC2_READY.items():
        got = param_value(params, name)
        if got != value:
            missing[name] = got
    return missing


for _ in range(40):
    try:
        get("http://127.0.0.1:8084/api/state")
        break
    except Exception:
        time.sleep(0.5)
else:
    fail("Owner HTTP down")

deadline = time.time() + WAIT_S
diag = {}
while time.time() < deadline:
    diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
    origin = diag.get("ekf_origin") or {}
    setup = diag.get("local_ekf_setup")
    params = diag.get("parameters") or {}
    texts = [row.get("text") for row in (diag.get("statustext") or []) if row.get("text")]
    s3 = [text for text in texts if str(text).startswith("S3SRC")]
    if isinstance(setup, str) and setup.startswith("BLOCKED_"):
        break
    origin_ready = origin_ok(origin)
    parsed = latest_src2(s3)
    src_ok = ACTION == "origin" or (parsed is not None and parsed["index"] == 1)
    setup_ok = setup in (
        ("ORIGIN_CONFIRMED",) if ACTION == "origin" else ("SRC2_SOURCE_SET_CONFIRMED",)
    )
    if origin_ready and src_ok and setup_ok:
        break
    time.sleep(0.5)

pid = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "MainPID", "--value"], text=True
).strip()
cmdline = Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode().strip()
dropins = subprocess.check_output(
    ["systemctl", "show", "ugv-hmi.service", "-p", "DropInPaths", "--value"], text=True
).strip().split()
nav = get("http://127.0.0.1:8084/api/externalnav")
align = get("http://127.0.0.1:8084/api/alignment-status")
stop = get("http://127.0.0.1:8084/api/production-stop")
state = get("http://127.0.0.1:8084/api/state")
service = get("http://127.0.0.1:8084/api/service/status")
diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
pwm = diag.get("brake_pwm") or {}
origin = diag.get("ekf_origin") or {}
params = diag.get("parameters") or {}
texts = [row.get("text") for row in (diag.get("statustext") or []) if row.get("text")]
s3 = [text for text in texts if str(text).startswith("S3SRC")]
traction = stop.get("traction_readiness") or {}
attempted = diag.get("diagnostic_requests_attempted") or []
report = {
    "pid": pid,
    "boot": BOOT,
    "cmdline": cmdline,
    "last_dropin": dropins[-1] if dropins else "",
    "protected_sha": hashlib.sha256(PROTECTED.read_bytes()).hexdigest(),
    "motion_admit": Path("/run/ugv-day44/motion-admit.json").is_file(),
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
    "traction_readiness": traction,
    "pwm5": pwm.get("servo5_raw_us"),
    "pwm6": pwm.get("servo6_raw_us"),
    "brake_command": pwm.get("brake_command"),
    "inhibit": Path("/run/ugv-disarm-policy/inhibit").is_file(),
    "service_mode": service.get("service_mode"),
    "local_ekf_setup": diag.get("local_ekf_setup"),
    "ekf_origin": diag.get("ekf_origin"),
    "s3src": s3[-1] if s3 else None,
    "src2_params_ready": src2_params_ready(params),
    "src2_params_missing": missing_src2(params),
    "attempted_count": len(attempted),
    "origin_requested": "GPS_GLOBAL_ORIGIN" in attempted,
    "wait_s": WAIT_S,
    "in_progress": diag.get("local_ekf_setup") in IN_PROGRESS,
}
print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
if report["protected_sha"] != EXPECTED_PROTECTED_SHA:
    fail("protected drop-in changed")
if not OVERLAY.is_file() or dropins[-1] != str(OVERLAY):
    fail("window overlay is not active")
for token in REQUIRED:
    if token not in cmdline:
        fail("missing " + token)
for token in FORBIDDEN:
    if token in cmdline:
        fail("forbidden live arg " + token)
if report["motion_admit"]:
    fail("motion-admit.json present")
if nav.get("tx_enabled") is not False or nav.get("sent") != 0 or nav.get("nav_bench_tx"):
    fail("TX not idle")
if align.get("alignment_verified") is not False or align.get("reason") != "RECORD_BOOT_MISMATCH":
    fail("alignment gate changed")
if state.get("pixhawk_mode") != 4 or state.get("pixhawk_disarmed") is not True:
    fail("not HOLD DISARMED")
if not stop.get("stop_latch") or stop.get("movement_allowed") or stop.get("drive_control_activated"):
    fail("STOP/movement gate")
if traction.get("ready") is not False or traction.get("reason") != "BRAKE_HOLD_ONLY":
    fail("traction not BRAKE_HOLD_ONLY")
if pwm.get("servo5_raw_us") != 999 or pwm.get("servo6_raw_us") != 999:
    fail("PWM not 999/999")
if pwm.get("brake_command") != "APPLY":
    fail("brake command not APPLY")
if not report["inhibit"]:
    fail("inhibit missing")
if report["service_mode"] is not False:
    fail("service mode active")
if (stop.get("web_brake") or {}).get("release_blocker") not in ("BRAKE_SERVICE_REQUIRED", "BRAKE_HOLD_ONLY"):
    fail("web RELEASE not blocked")
setup = diag.get("local_ekf_setup")
if setup in IN_PROGRESS:
    fail("local EKF still in progress: " + str(setup))
if ACTION == "src2" and not src2_params_ready(params):
    fail("SRC2 source params not yet in Owner cache")
if origin.get("latitude_deg") != 45 or origin.get("longitude_deg") != 15 or origin.get("altitude_msl_m") != 0:
    fail("origin cache is not 45/15/0")
if ACTION == "origin" and setup != "ORIGIN_CONFIRMED":
    fail("origin action not ORIGIN_CONFIRMED")
if ACTION == "src2":
    if setup != "SRC2_SOURCE_SET_CONFIRMED":
        fail("src2 selected set not confirmed: " + str(setup))
    parsed = latest_src2(s3)
    if parsed is None or parsed["index"] != 1:
        fail("fresh observer sample is not SRC2 set 1")
    if diag.get("local_ekf_setup") == "SRC2_ACK_ACCEPTED_SOURCE_UNVERIFIED":
        fail("ACK is not source-set proof")
print("WINDOW_POSTCHECK_OK")
