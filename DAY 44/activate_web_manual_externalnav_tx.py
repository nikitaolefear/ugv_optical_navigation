#!/usr/bin/env python3
"""Activate VESC_ISOLATED_WEB_MANUAL + ExternalNav TX (motors must stay disconnected).

Requires root and --i-have-live-admission --motors-remain-disconnected.
Does not ARM, RELEASE, or Motor Test. Can restore HOLD-only.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
UNIT = "ugv-hmi.service"
BOOT = Path("/proc/sys/kernel/random/boot_id")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")


def blocked(msg: str) -> None:
    raise SystemExit(f"TX_BLOCKED: {msg}")


def http(path, *, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def write_dropin(data: bytes, meta) -> None:
    with tempfile.TemporaryDirectory(dir=str(DROPIN.parent)) as scratch:
        staged = Path(scratch) / DROPIN.name
        staged.write_bytes(data)
        os.chown(staged, meta.st_uid, meta.st_gid)
        os.chmod(staged, meta.st_mode & 0o777)
        os.replace(staged, DROPIN)


def restart() -> None:
    subprocess.check_call(["systemctl", "daemon-reload"], timeout=10)
    subprocess.check_call(["systemctl", "restart", UNIT], timeout=30)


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
            stop = http("/api/production-stop")
            status = http("/api/service/status")
            nav = http("/api/externalnav")
            last = {"owner": pid, "stop": stop, "status": status, "nav": nav}
            if (
                stop.get("stop_latch") is True
                and stop.get("movement_allowed") is False
                and INHIBIT.is_file()
                and status.get("service_mode") is False
            ):
                return last
        except Exception as exc:  # noqa: BLE001
            last = {"error": str(exc)}
        time.sleep(0.4)
    blocked(f"owner not ready: {last}")


def activate() -> dict:
    boot = BOOT.read_text().strip()
    original = DROPIN.read_bytes()
    meta = DROPIN.stat()
    hold = b"  --functional-brake-boot-id current-hold-only"
    if original.count(hold) != 1:
        blocked("expected current-hold-only drop-in")
    if b"--isolated-brake-cycle" in original or b"--externalnav-tx" in original:
        blocked("already switched or unexpected drop-in")
    if b"--externalnav-observe-only" not in original:
        blocked("observe-only missing")
    temporary = original.replace(b"--externalnav-observe-only", b"--externalnav-tx")
    temporary = temporary.replace(
        hold,
        b"  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\\n"
        b"  --functional-brake-boot-id " + boot.encode(),
    )
    if b"--externalnav-tx" not in temporary or b"VESC_ISOLATED_WEB_MANUAL" not in temporary:
        blocked("failed to build TX drop-in")
    if b"--externalnav-observe-only" in temporary:
        blocked("observe-only still present")
    backup = Path(tempfile.mkdtemp(prefix="ugv-day44-extnav-tx.", dir="/var/lib"))
    (backup / "original.conf").write_bytes(original)
    (backup / "candidate.conf").write_bytes(temporary)
    write_dropin(temporary, meta)
    restart()
    ready = wait_owner()
    # Wait briefly for TX path to send if pose fresh.
    deadline = time.monotonic() + 8
    nav = ready["nav"]
    while time.monotonic() < deadline:
        nav = http("/api/externalnav")
        if nav.get("tx_enabled") is True and int(nav.get("sent") or 0) > 0:
            break
        time.sleep(0.4)
    result = {
        "state": "WEB_MANUAL_EXTERNALNAV_TX",
        "backup": str(backup),
        "boot": boot,
        "owner": ready["owner"],
        "service_mode": ready["status"].get("service_mode"),
        "limits": ready["status"].get("limits"),
        "stop_latch": ready["stop"].get("stop_latch"),
        "movement_allowed": ready["stop"].get("movement_allowed"),
        "nav": {
            "tx_enabled": nav.get("tx_enabled"),
            "sent": nav.get("sent"),
            "alignment_verified": nav.get("alignment_verified"),
            "marker": nav.get("marker"),
            "reason": nav.get("reason"),
            "pose_fresh": nav.get("pose_fresh"),
            "tx_fresh": nav.get("tx_fresh"),
        },
    }
    (backup / "activate-result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if nav.get("tx_enabled") is not True:
        blocked("tx_enabled is not true")
    return result


def restore() -> dict:
    # Restore from newest backup if present, else rewrite HOLD-only.
    backups = sorted(Path("/var/lib").glob("ugv-day44-extnav-tx.*"))
    meta = DROPIN.stat()
    if not backups:
        blocked("no TX backup found")
    original = (backups[-1] / "original.conf").read_bytes()
    write_dropin(original, meta)
    restart()
    ready = wait_owner()
    nav = http("/api/externalnav")
    result = {
        "state": "HOLD_ONLY_RESTORED",
        "backup": str(backups[-1]),
        "owner": ready["owner"],
        "nav_tx_enabled": nav.get("tx_enabled"),
        "service_mode": ready["status"].get("service_mode"),
    }
    print(json.dumps(result, indent=2))
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("activate", "restore"))
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    parser.add_argument("--motors-remain-disconnected", action="store_true")
    args = parser.parse_args(argv)
    if os.geteuid() != 0:
        blocked("root required")
    if not args.i_have_live_admission:
        blocked("live admission required")
    if args.action == "activate":
        if not args.motors_remain_disconnected:
            blocked("--motors-remain-disconnected required for TX activate")
        activate()
        return 0
    restore()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
