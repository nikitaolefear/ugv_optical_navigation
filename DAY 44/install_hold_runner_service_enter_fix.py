#!/usr/bin/env python3
"""Update only hold_runner.py from admitted commit a6da0b62, then re-check SERVICE enter/exit.

Does not change Lua, ExternalNav, or VESC. Does not ARM, RELEASE, or Motor Test.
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
from pathlib import Path

LIVE = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
CANDIDATE = Path("/var/lib/ugv-day44-hold-runner-fix/candidate/hold_runner.py")
EXPECTED = "1ad54b612871e25517fee81312b88a3315f7724b637a7de724daf056cc1e41f7"
UNIT = "ugv-hmi.service"
BOOT = "70186241-b128-4f9c-8ef1-1a6e9358c987"
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
CHECK = Path("/var/lib/ugv-day44-hold-runner-fix/check-service-enter-exit.py")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def http(path, *, port=8084, post=False):
    import urllib.request

    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=b"{}" if post else None,
        headers={"Content-Type": "application/json"} if post else {},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def wait_owner(seconds=25):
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
        except Exception as exc:  # noqa: BLE001 — poll until deadline
            last = {"error": str(exc)}
        time.sleep(0.4)
    raise RuntimeError(f"Protected HOLD-only not ready: {last}")


def install():
    if os.geteuid() != 0:
        raise RuntimeError("root required")
    if Path("/proc/sys/kernel/random/boot_id").read_text().strip() != BOOT:
        raise RuntimeError("boot id mismatch")
    if not CANDIDATE.is_file():
        raise RuntimeError("candidate missing")
    got = sha256(CANDIDATE)
    if got != EXPECTED:
        raise RuntimeError(f"candidate sha mismatch: {got}")
    before = sha256(LIVE)
    backup_root = Path(tempfile.mkdtemp(prefix="ugv-day44-hold-runner.", dir="/var/lib"))
    backup = backup_root / "hold_runner.py.before"
    shutil.copy2(LIVE, backup)
    if sha256(backup) != before:
        raise RuntimeError("backup sha mismatch")
    meta = {
        "boot": BOOT,
        "before_sha256": before,
        "candidate_sha256": got,
        "admitted_commit": "a6da0b62bb7994684249d52df0562ca688880793",
        "backup": str(backup),
        "live": str(LIVE),
    }
    (backup_root / "install-meta.json").write_text(json.dumps(meta, indent=2) + "\n")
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
        shutil.copy2(backup, LIVE)
        run(["systemctl", "start", UNIT])
        raise RuntimeError(f"live sha mismatch after install: {after}; rolled back")
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "start", UNIT])
    hold = wait_owner()
    print(json.dumps({"installed": True, "after_sha256": after, "hold": hold}, indent=2), flush=True)
    return backup_root, after, hold


def rollback(backup_root: Path):
    backup = backup_root / "hold_runner.py.before"
    if not backup.is_file():
        raise RuntimeError("backup missing")
    run(["systemctl", "stop", UNIT])
    time.sleep(1.0)
    shutil.copy2(backup, LIVE)
    run(["systemctl", "start", UNIT])
    return wait_owner()


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "install-and-accept"
    if action == "install-and-accept":
        backup_root, after, hold = install()
        print(json.dumps({"pre_accept_hold": hold}, indent=2), flush=True)
        try:
            run([sys.executable, str(CHECK)])
        except Exception:
            print(json.dumps({"acceptance": "FAIL", "rolling_back": True}), flush=True)
            restored = rollback(backup_root)
            print(json.dumps({"rolled_back": True, "hold": restored}, indent=2), flush=True)
            raise
        restored = wait_owner()
        dropin = DROPIN.read_text(encoding="utf-8")
        result = {
            "acceptance": "PASS",
            "live_sha256": after,
            "admitted_commit": "a6da0b62bb7994684249d52df0562ca688880793",
            "backup": str(backup_root),
            "hold_only_restored": (
                "current-hold-only" in dropin
                and "VESC_ISOLATED_WEB_MANUAL" not in dropin
                and restored["service_mode"] is False
            ),
            "hold": restored,
            "dropin_has_web_manual": "VESC_ISOLATED_WEB_MANUAL" in dropin,
        }
        (backup_root / "acceptance-result.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result, indent=2), flush=True)
        return 0
    if action == "rollback":
        backup_root = Path(sys.argv[2])
        print(json.dumps({"hold": rollback(backup_root)}, indent=2), flush=True)
        return 0
    raise SystemExit(f"unknown action: {action}")


if __name__ == "__main__":
    raise SystemExit(main())
