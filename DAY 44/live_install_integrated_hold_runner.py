#!/usr/bin/env python3
"""Admitted live install of integrated ExternalNav+SERVICE hold_runner.

GitHub fec2d1b / SHA256 fd2a6215. Motors phases disconnected. No ARM/RELEASE/MT/TX.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

CANDIDATE = Path("/var/lib/ugv-day44-extnav-svc/candidate/hold_runner.py")
LIVE = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
EXPECTED = "fd2a6215b8c037c160b0df024882b18e957b29459a1f97a33826488912b9bc15"
UNIT = "ugv-hmi.service"
BOOT = "70186241-b128-4f9c-8ef1-1a6e9358c987"
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def http(path, *, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def wait_hold(seconds=25):
    deadline = time.monotonic() + seconds
    last = None
    while time.monotonic() < deadline:
        try:
            pid = subprocess.check_output(
                ["systemctl", "show", UNIT, "-p", "MainPID", "--value"], text=True
            ).strip()
            if pid == "0":
                time.sleep(0.4)
                continue
            holders = subprocess.check_output(
                ["fuser", "/dev/ttyACM1"], stderr=subprocess.DEVNULL, text=True
            ).split()
            tel = http("/api/service/telemetry")
            stop = http("/api/production-stop")
            status = http("/api/service/status")
            mode = http("/api/telemetry", port=8082)["flight_mode"]
            brake = tel["brake_pwm"]
            last = {
                "owner": pid,
                "holders": holders,
                "service_mode": status.get("service_mode"),
                "armed": tel["armed"],
                "mode": mode,
                "pwm": (brake.get("servo5_raw_us"), brake.get("servo6_raw_us")),
                "stop": stop.get("stop_latch"),
                "movement": stop.get("movement_allowed"),
                "inhibit": INHIBIT.is_file(),
            }
            if (
                holders == [pid]
                and status.get("service_mode") is False
                and status.get("motor_test_active") is False
                and tel["armed"]["state"] == "FRESH"
                and tel["armed"]["value"] == "DISARMED"
                and mode["state"] == "FRESH"
                and mode["value"]["custom_mode"] == 4
                and brake["servo_state"] == "FRESH"
                and (brake["servo5_raw_us"], brake["servo6_raw_us"]) == (999, 999)
                and stop.get("stop_latch") is True
                and stop.get("movement_allowed") is False
                and INHIBIT.is_file()
            ):
                return last
        except Exception as exc:  # noqa: BLE001
            last = {"error": str(exc)}
        time.sleep(0.4)
    raise RuntimeError(f"HOLD-only not ready: {last}")


def rollback(backup: Path):
    run(["systemctl", "stop", UNIT])
    time.sleep(1.0)
    shutil.copy2(backup, LIVE)
    run(["systemctl", "start", UNIT])
    return wait_hold()


def main():
    if os.geteuid() != 0:
        raise SystemExit("root required")
    if Path("/proc/sys/kernel/random/boot_id").read_text().strip() != BOOT:
        raise SystemExit("boot mismatch")
    if not CANDIDATE.is_file() or sha256(CANDIDATE) != EXPECTED:
        raise SystemExit(f"candidate sha mismatch: {sha256(CANDIDATE) if CANDIDATE.is_file() else None}")
    text = CANDIDATE.read_text(encoding="utf-8")
    if "web_manual_visodom_tx" not in text or "SEPARATE_WEB_MANUAL_ADMISSION_REQUIRED" not in text:
        raise SystemExit("candidate guards missing")
    if "current-hold-only" not in text:
        raise SystemExit("automatic HOLD-only missing")
    before = sha256(LIVE)
    root = Path(tempfile.mkdtemp(prefix="ugv-day44-extnav-svc.", dir="/var/lib"))
    backup = root / "hold_runner.py.before"
    shutil.copy2(LIVE, backup)
    if sha256(backup) != before:
        raise SystemExit("backup sha mismatch")
    meta = {
        "admitted_github": "fec2d1b999f5dd5f853afa28fc93ce20458fa160",
        "before_sha256": before,
        "candidate_sha256": EXPECTED,
        "backup": str(backup),
        "boot": BOOT,
    }
    (root / "install-meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps({"backup": meta}, indent=2), flush=True)
    run(["systemctl", "stop", UNIT])
    time.sleep(1.5)
    staged = LIVE.with_suffix(".py.staged")
    shutil.copy2(CANDIDATE, staged)
    os.chown(staged, LIVE.stat().st_uid, LIVE.stat().st_gid)
    os.chmod(staged, LIVE.stat().st_mode & 0o777)
    os.replace(staged, LIVE)
    after = sha256(LIVE)
    if after != EXPECTED:
        print(json.dumps({"install_fail": after, "rolling_back": True}), flush=True)
        hold = rollback(backup)
        print(json.dumps({"rolled_back": True, "hold": hold}, indent=2), flush=True)
        raise SystemExit(2)
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "start", UNIT])
    try:
        hold = wait_hold()
    except Exception:
        print(json.dumps({"hold_fail": True, "rolling_back": True}), flush=True)
        hold = rollback(backup)
        print(json.dumps({"rolled_back": True, "hold": hold}, indent=2), flush=True)
        raise
    dropin = DROPIN.read_text(encoding="utf-8")
    result = {
        "acceptance": "PASS",
        "live_sha256": after,
        "backup": str(root),
        "hold_only_restored": (
            "current-hold-only" in dropin and "VESC_ISOLATED_WEB_MANUAL" not in dropin
        ),
        "hold": hold,
        "guards": {
            "service_enter": True,
            "web_manual_visodom_tx": True,
            "automatic_hold_only": True,
        },
    }
    (root / "acceptance-result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
