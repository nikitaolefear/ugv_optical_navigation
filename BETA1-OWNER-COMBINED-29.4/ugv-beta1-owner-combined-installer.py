#!/usr/bin/env python3
"""UGV Beta 1.0 combined Owner installer for Mission IPC 29.2 and NAV BOOT 29.3.

Commands: verify | preflight | apply | status | rollback
Applies 29.2 then 29.3. Rolls back 29.3 then 29.2.
Does not overwrite one package's Owner fixes with the other.
Does not restart Owner, enable TX, ARM, RELEASE, START, or change Pixhawk.
Does not install itself; Codex performs physical apply.
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INSTALL_29_2 = ROOT / "BETA1-OWNER-MISSION-IPC-29.2" / "ugv-beta1-owner-mission-ipc-installer.py"
INSTALL_29_3 = ROOT / "BETA1-NAV-BOOT-29.3" / "ugv-beta1-nav-boot-installer.py"
DEFAULT_PAYLOAD = Path("/var/lib/ugv-day30-4e59f5a/payload")
DEFAULT_FIRST_MOTION = Path("/var/lib/ugv-day42-first-motion")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-owner-combined-backup")


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(installer: Path, command: str, extra):
    cmd = [sys.executable, str(installer), command, *extra]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout, end="")
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, end="", file=sys.stderr)
        fail("REFUSE_COMBINED " + installer.name + " " + command, result.returncode)
    return result


def extras(args, backup_name):
    extra = ["--payload", str(args.payload), "--backup", str(args.backup / backup_name)]
    if args.local:
        extra.append("--local")
    return extra


def extras_29_2(args):
    extra = extras(args, "29.2")
    extra.extend(["--first-motion", str(args.first_motion)])
    return extra


def cmd_verify():
    if not INSTALL_29_2.is_file() or not INSTALL_29_3.is_file():
        fail("REFUSE_MISSING_CHILD_INSTALLER")
    run(INSTALL_29_2, "verify", [])
    run(INSTALL_29_3, "verify", [])
    print("VERIFY_OK")
    print("ORDER_APPLY", "29.2 then 29.3")
    print("ORDER_ROLLBACK", "29.3 then 29.2")
    print("INSTALLER_29_2", digest(INSTALL_29_2))
    print("INSTALLER_29_3", digest(INSTALL_29_3))
    print("NO_INSTALL")
    print("OWNER_RESTART_NOT_PERFORMED")
    print("PI_UNCHANGED")


def cmd_preflight(args):
    run(INSTALL_29_2, "preflight", extras_29_2(args))
    run(INSTALL_29_3, "preflight", extras(args, "29.3"))
    print("PREFLIGHT_OK")
    print("COMBINED")


def cmd_apply(args):
    args.backup.mkdir(parents=True, exist_ok=True)
    run(INSTALL_29_2, "apply", extras_29_2(args))
    try:
        run(INSTALL_29_3, "apply", extras(args, "29.3"))
    except SystemExit:
        run(INSTALL_29_2, "rollback", extras_29_2(args))
        raise
    print("APPLY_OK combined Owner packages installed; Owner not restarted; TX unchanged")
    print("HEARTBEAT_GATE_1_5_PRESERVED")
    print("NAV_BOOT_PRESERVED")
    print("MISSION_IPC_PRESERVED")


def cmd_status(args):
    run(INSTALL_29_2, "status", extras_29_2(args))
    run(INSTALL_29_3, "status", extras(args, "29.3"))
    print("STATUS_OK")


def cmd_rollback(args):
    backup_29_3 = args.backup / "29.3"
    backup_29_2 = args.backup / "29.2"
    if backup_29_3.is_dir():
        run(INSTALL_29_3, "rollback", extras(args, "29.3"))
    if backup_29_2.is_dir():
        run(INSTALL_29_2, "rollback", extras_29_2(args))
    print("ROLLBACK_OK combined baseline restored; Owner not restarted")
    print("PI_RESTART_NOT_PERFORMED")


def main():
    parser = argparse.ArgumentParser(description="Combined Owner installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD)
    parser.add_argument("--first-motion", type=Path, default=DEFAULT_FIRST_MOTION)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args)
        return
    if args.command == "apply":
        cmd_apply(args)
        return
    if args.command == "status":
        cmd_status(args)
        return
    cmd_rollback(args)


if __name__ == "__main__":
    main()
