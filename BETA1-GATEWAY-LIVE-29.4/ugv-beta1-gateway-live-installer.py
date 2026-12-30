#!/usr/bin/env python3
"""UGV Beta 1.0 Gateway LIVE ingress installer.

Commands: verify | preflight | apply | status | rollback
Adds a separate UID-limited LIVE ingress and explicit mission/motion routing.
Keeps the legacy ingress, authorization, and single Owner.
Does not restart Gateway or Owner, enable TX, ARM, RELEASE, START, or change Pixhawk.
Does not install itself; Codex performs physical apply.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import stat
import sys

HERE = Path(__file__).resolve().parent
PAYLOAD = HERE / "payload" / "disarm_control"
BASELINE = HERE / "baseline"
DEFAULT_PACKAGE = Path("/opt/ugv-disarm/package")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-gateway-live-backup")
FILES = ("gateway.py", "ipc.py")


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path):
    return digest(path.read_bytes()) if path.is_file() else None


def lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def targets(package: Path):
    folder = package / "disarm_control"
    return {name: folder / name for name in FILES}


def src_text(name: str) -> str:
    return (PAYLOAD / name).read_text(encoding="utf-8")


def baseline_text(name: str) -> str:
    return (BASELINE / name).read_text(encoding="utf-8")


def is_installed(name: str, text: str) -> bool:
    if name == "gateway.py":
        return all(token in text for token in (
            "--live-socket", "LIVE_WRITE_OPS", "MOTION_START", "mission_preview",
        ))
    if name == "ipc.py":
        return all(token in text for token in (
            "MOTION_OPERATIONS", "arm_operations", "MISSION_PREVIEW",
        ))
    return False


def planned(files):
    out = {}
    for name, path in files.items():
        if not path.is_file():
            fail("REFUSE_MISSING " + name)
        text = path.read_text(encoding="utf-8")
        if is_installed(name, text):
            patched = text
        elif lf(text) == lf(baseline_text(name)) or file_digest(path) == file_digest(BASELINE / name):
            patched = src_text(name)
        else:
            fail("REFUSE_LIVE_HASH_MISMATCH " + name)
        out[name] = {
            "path": path,
            "current": text,
            "patched": patched,
            "needed": lf(text) != lf(patched),
        }
    return out


def classify(plan) -> str:
    if all(is_installed(name, row["patched"]) and not row["needed"] for name, row in plan.items()):
        return "INSTALLED"
    return "BASELINE"


def cmd_verify():
    if not is_installed("gateway.py", src_text("gateway.py")):
        fail("VERIFY_FAIL gateway")
    if not is_installed("ipc.py", src_text("ipc.py")):
        fail("VERIFY_FAIL ipc")
    print("VERIFY_OK")
    print("LIVE_OPS STATUS ARM DISARM MISSION_PREVIEW MISSION_REQUEST MOTION_START MOTION_PAUSE MOTION_RESUME MOTION_STOP MOTION_STATUS")
    print("NO_UNIVERSAL_PROXY")
    print("NO_INSTALL")
    print("PI_UNCHANGED")


def cmd_preflight(package: Path, backup: Path):
    plan = planned(targets(package))
    print("PACKAGE", package)
    for name, row in plan.items():
        print("FILE", name, row["path"], file_digest(row["path"]))
    print("STATE", classify(plan))
    print("PREFLIGHT_OK")
    print("BACKUP", backup)
    print("GATEWAY_RESTART_NOT_PERFORMED")
    return plan


def _write_atomic(path: Path, data: bytes):
    tmp = path.with_name(path.name + ".gatewaylive-tmp")
    tmp.write_bytes(data)
    mode = path.stat().st_mode if path.exists() else 0o644
    os.chmod(tmp, stat.S_IMODE(mode) or 0o644)
    os.replace(tmp, path)


def cmd_apply(package: Path, backup: Path):
    plan = cmd_preflight(package, backup)
    if classify(plan) == "INSTALLED":
        print("APPLY_OK already installed; Gateway not restarted")
        return
    backup.mkdir(parents=True, exist_ok=True)
    written = []
    try:
        for name, row in plan.items():
            path = Path(row["path"])
            shutil.copy2(path, backup / name)
            _write_atomic(path, lf(row["patched"]).encode("utf-8"))
            written.append(path)
            if not is_installed(name, path.read_text(encoding="utf-8")):
                raise RuntimeError("post-apply marker missing " + name)
    except Exception:
        for path in written:
            src = backup / path.name
            if src.is_file():
                shutil.copy2(src, path)
        raise
    print("APPLY_OK LIVE Gateway ingress installed; Gateway not restarted")
    print("NOTE change appears after a separately admitted Gateway restart")
    print("LEGACY_INGRESS_PRESERVED")


def cmd_status(package: Path, backup: Path):
    plan = planned(targets(package))
    print("STATE", classify(plan))
    for name, row in plan.items():
        print("HASH", name, file_digest(row["path"]))
    print("BACKUP_PRESENT", backup.is_dir())
    print("GATEWAY_RESTART_NOT_PERFORMED")


def cmd_rollback(package: Path, backup: Path):
    files = targets(package)
    if not backup.is_dir():
        fail("REFUSE_BACKUP_MISSING")
    for name, path in files.items():
        src = backup / name
        if not src.is_file():
            fail("REFUSE_BACKUP_HASH " + name)
        shutil.copy2(src, path)
    print("ROLLBACK_OK baseline restored; Gateway not restarted")


def main():
    parser = argparse.ArgumentParser(description="Gateway LIVE installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--package", type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args.package, args.backup)
        return
    if args.command == "apply":
        cmd_apply(args.package, args.backup)
        return
    if args.command == "status":
        cmd_status(args.package, args.backup)
        return
    cmd_rollback(args.package, args.backup)


if __name__ == "__main__":
    main()
