#!/usr/bin/env python3
"""Install MT ACK/STATUSTEXT journal patch + WEB MANUAL+TX drop-in.

Requires root and --i-have-live-admission.
Does not ARM or Motor Test. Restores via companion restore script / backups.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
UNIT = "ugv-hmi.service"
BOOT = Path("/proc/sys/kernel/random/boot_id")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
OWNER = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
SRC = Path("/tmp/day44-mt-journal")
RESULT = Path("/var/lib/ugv-day44-mt-arm/install-journal-webmanual.json")


def blocked(msg: str) -> None:
    raise SystemExit(f"INSTALL_BLOCKED: {msg}")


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


def install_files(backup: Path) -> dict:
    mapping = {
        "hold_runner.py": OWNER / "hold_runner.py",
        "bench_motor_test.py": OWNER / "bench_motor_test.py",
        "service_mode.py": OWNER / "service_mode.py",
    }
    # service_mode also imported as top-level sibling in some boots
    sibling = OWNER.parent / "service_mode.py"
    installed = {}
    for name, dest in mapping.items():
        src = SRC / name
        if not src.is_file():
            blocked(f"missing source {src}")
        text = src.read_text(encoding="utf-8")
        if name == "hold_runner.py" and "latched_ack_209" not in text:
            blocked("hold_runner missing ACK latch")
        if name == "bench_motor_test.py" and "tx_only" not in text:
            blocked("bench_motor_test missing tx_only marker")
        bak = backup / name
        shutil.copy2(dest, bak)
        with tempfile.TemporaryDirectory(dir=str(dest.parent)) as scratch:
            staged = Path(scratch) / name
            staged.write_text(text, encoding="utf-8")
            os.chmod(staged, dest.stat().st_mode & 0o777)
            os.chown(staged, dest.stat().st_uid, dest.stat().st_gid)
            os.replace(staged, dest)
        installed[name] = {
            "dest": str(dest),
            "backup": str(bak),
            "sha256": subprocess.check_output(["sha256sum", str(dest)], text=True).split()[0],
        }
    # Keep sibling service_mode in sync if present and previously used
    if sibling.is_file():
        shutil.copy2(sibling, backup / "service_mode.sibling.py")
        text = (SRC / "service_mode.py").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory(dir=str(sibling.parent)) as scratch:
            staged = Path(scratch) / "service_mode.py"
            staged.write_text(text, encoding="utf-8")
            os.chmod(staged, sibling.stat().st_mode & 0o777)
            os.chown(staged, sibling.stat().st_uid, sibling.stat().st_gid)
            os.replace(staged, sibling)
        installed["service_mode.sibling"] = str(sibling)
    # Clear pycache for stop_latch_test
    pyc = OWNER / "__pycache__"
    if pyc.is_dir():
        shutil.rmtree(pyc)
    return installed


def switch_dropin(backup: Path) -> str:
    boot = BOOT.read_text().strip()
    original = DROPIN.read_bytes()
    meta = DROPIN.stat()
    (backup / "original.conf").write_bytes(original)
    hold = b"  --functional-brake-boot-id current-hold-only"
    if original.count(hold) != 1:
        blocked("expected current-hold-only drop-in")
    temporary = original.replace(b"--externalnav-observe-only", b"--externalnav-tx")
    temporary = temporary.replace(
        hold,
        b"  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\\n"
        b"  --functional-brake-boot-id " + boot.encode(),
    )
    if b"--externalnav-tx" not in temporary or b"VESC_ISOLATED_WEB_MANUAL" not in temporary:
        blocked("failed to build WEB MANUAL+TX drop-in")
    if b"--externalnav-observe-only" in temporary:
        blocked("observe-only still present")
    (backup / "candidate.conf").write_bytes(temporary)
    write_dropin(temporary, meta)
    return boot


def restart_and_wait() -> dict:
    subprocess.check_call(["systemctl", "daemon-reload"], timeout=10)
    subprocess.check_call(["systemctl", "restart", UNIT], timeout=30)
    deadline = time.monotonic() + 30
    last = None
    while time.monotonic() < deadline:
        try:
            pid = subprocess.check_output(
                ["systemctl", "show", UNIT, "-p", "MainPID", "--value"], text=True
            ).strip()
            if pid in ("", "0"):
                time.sleep(0.4)
                continue
            stop = http("/api/production-stop")
            status = http("/api/service/status")
            last = {"owner": pid, "stop": stop, "status": status}
            if (
                stop.get("stop_latch") is True
                and stop.get("movement_allowed") is False
                and INHIBIT.is_file()
                and status.get("service_mode") is False
            ):
                # confirm journal patch loaded
                hr = (OWNER / "hold_runner.py").read_text(encoding="utf-8")
                if "latched_ack_209" not in hr:
                    blocked("running tree lost ACK latch after restart")
                return last
        except Exception as exc:  # noqa: BLE001
            last = {"error": str(exc)}
        time.sleep(0.4)
    blocked(f"owner not ready: {last}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    args = parser.parse_args()
    if os.geteuid() != 0:
        blocked("root required")
    if not args.i_have_live_admission:
        blocked("live admission required")
    if not INHIBIT.is_file():
        blocked("inhibit missing")
    stop = http("/api/production-stop")
    if stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False:
        blocked(f"unsafe stop state: {stop}")
    svc = http("/api/service/status")
    if svc.get("service_mode") is not False:
        blocked("SERVICE MODE must be inactive before update")

    backup = Path(tempfile.mkdtemp(prefix="ugv-day44-mt-journal.", dir="/var/lib"))
    installed = install_files(backup)
    boot = switch_dropin(backup)
    ready = restart_and_wait()
    nav = {}
    try:
        nav = http("/api/externalnav")
    except Exception as exc:  # noqa: BLE001
        nav = {"error": str(exc)}
    result = {
        "state": "JOURNAL_PATCH_WEB_MANUAL_TX",
        "backup": str(backup),
        "boot": boot,
        "installed": installed,
        "owner": ready["owner"],
        "service_mode": ready["status"].get("service_mode"),
        "stop_latch": ready["stop"].get("stop_latch"),
        "movement_allowed": ready["stop"].get("movement_allowed"),
        "nav_tx_enabled": nav.get("tx_enabled"),
        "latched_ack_present": True,
    }
    RESULT.parent.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (backup / "install-result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
