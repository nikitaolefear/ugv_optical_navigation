#!/usr/bin/env python3
"""UGV Beta 1.0 LIVE Control 29.6 installer.

Commands: verify | preflight | apply | status | rollback
Upgrades the existing /opt/ugv-beta1-control tree. Does not create an isolated
app. Does not restart Owner or Gateway. Does not enable TX, ARM, RELEASE,
START, or physical motion. Physical apply is Codex.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PAYLOAD = HERE / "payload"
MANIFEST = PAYLOAD / "MANIFEST.json"
DEFAULT_ROOT = Path("/opt/ugv-beta1-control")
DEFAULT_UNITS = Path("/etc/systemd/system")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-live-control-29.6-backup")
DROPIN_DIR = Path("/etc/systemd/system/ugv-beta1-control-backend.service.d")
DROPIN = DROPIN_DIR / "live-29.6.conf"
UNITS = (
    "ugv-beta1-control-backend.service",
    "ugv-beta1-control-frontend.service",
)
OWNER = "ugv-hmi.service"
DROPIN_TEXT = """[Service]
Environment=BETA1_LIVE_GATEWAY=0
Environment=BETA1_LIVE_COMMANDS=0
Environment=BETA1_LIVE_PROTECTIVE=0
Environment=BETA1_LIVE_SOCKET=/run/ugv-command/live.sock
"""


def fail(code):
    raise RuntimeError(code)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_manifest():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    files = data.get("files") or {}
    if not files:
        fail("REFUSE_EMPTY_PAYLOAD")
    for name, digest in files.items():
        path = PAYLOAD / name
        if path.is_symlink() or not path.is_file():
            fail("REFUSE_MISSING_PAYLOAD " + name)
        if sha256(path) != digest:
            fail("PAYLOAD_HASH_MISMATCH " + name)
        if path.suffix == ".py":
            compile(path.read_bytes(), name, "exec")
    return files


def local_mode(args):
    return bool(args.local or os.environ.get("UGV_LIVE_CONTROL_ROOT"))


def paths(args):
    root = Path(os.environ.get("UGV_LIVE_CONTROL_ROOT") or args.root or DEFAULT_ROOT)
    units = Path(os.environ.get("UGV_LIVE_CONTROL_UNITS") or args.units or DEFAULT_UNITS)
    backup = Path(os.environ.get("UGV_LIVE_CONTROL_BACKUP") or args.backup or DEFAULT_BACKUP)
    return root, units, backup


def boot_links(units: Path):
    wants = units / "multi-user.target.wants"
    return {wants / name: "../" + name for name in UNITS}


def require_existing(root: Path, units: Path):
    if not root.is_dir() or root.is_symlink():
        fail("REFUSE_MISSING_CONTROL_ROOT")
    for rel in (
        "BETA1-LIVE-CONTROL/start_backend.py",
        "hmi/beta1-frontend/serve.py",
        "deploy_snapshot_20261116/hmi/web_hmi/beta1/__init__.py",
    ):
        path = root / rel
        if not path.is_file() or path.is_symlink():
            fail("REFUSE_MISSING_INSTALLED_FILE " + rel)
    for name in UNITS:
        unit = units / name
        if not unit.is_file() or unit.is_symlink():
            fail("REFUSE_MISSING_UNIT " + name)
    wants = units / "multi-user.target.wants"
    if wants.exists() and (wants.is_symlink() or not wants.is_dir()):
        fail("REFUSE_WANTS_DIRECTORY")
    for path, target in boot_links(units).items():
        if os.path.lexists(path) and path.is_symlink() and os.readlink(path) != target:
            fail("UNEXPECTED_EXISTING_LINK " + str(path))


def owner_identity():
    def show(prop):
        return subprocess.check_output(
            ["systemctl", "show", OWNER, "-p", prop, "--value"], text=True
        ).strip()
    pid = int(show("MainPID") or "0")
    if pid <= 1 or show("ActiveState") != "active":
        fail("REFUSE_OWNER_STATE")
    return pid, show("ExecStart")


def copy_payload(root: Path, files):
    for name in files:
        src = PAYLOAD / name
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def backup_files(root: Path, files, backup: Path, dropin: Path):
    if backup.exists():
        fail("REFUSE_EXISTING_BACKUP")
    backup.mkdir(parents=True)
    saved = []
    for name in files:
        src = root / name
        dest = backup / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.is_file():
            shutil.copy2(src, dest)
            saved.append(name)
    meta = {"files": saved, "dropin_existed": dropin.is_file()}
    if dropin.is_file():
        shutil.copy2(dropin, backup / "live-29.6.conf")
    (backup / "MANIFEST.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def restore_backup(root: Path, backup: Path, dropin: Path):
    meta = json.loads((backup / "MANIFEST.json").read_text(encoding="utf-8"))
    for name in meta["files"]:
        src = backup / name
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
    if meta.get("dropin_existed"):
        dropin.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(backup / "live-29.6.conf", dropin)
    elif dropin.exists():
        dropin.unlink()


def write_dropin(dropin: Path):
    dropin.parent.mkdir(parents=True, exist_ok=True)
    dropin.write_text(DROPIN_TEXT, encoding="ascii")


def restart_control():
    subprocess.run(["systemctl", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "restart", *UNITS], check=True)


def classify(root: Path, files):
    missing = []
    mismatched = []
    for name, digest in files.items():
        path = root / name
        if not path.is_file():
            missing.append(name)
        elif sha256(path) != digest:
            mismatched.append(name)
    if not missing and not mismatched:
        return "INSTALLED"
    if missing and not any((root / name).is_file() for name in files):
        return "MISSING"
    if mismatched and not missing:
        return "BASELINE"
    return "MIXED"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--root")
    parser.add_argument("--units")
    parser.add_argument("--backup")
    args = parser.parse_args()
    files = load_manifest()
    if args.command == "verify":
        print("PAYLOAD_OK", len(files))
        return
    root, units, backup = paths(args)
    local = local_mode(args)
    dropin = (units / "ugv-beta1-control-backend.service.d" / "live-29.6.conf") if local else DROPIN
    if args.command == "status":
        print(classify(root, files))
        for path, target in boot_links(units).items():
            present = path.is_symlink() and os.readlink(path) == target
            print(path.name, "BOOT_LINK_PRESENT" if present else "NO_MANAGED_BOOT_LINK")
        return
    require_existing(root, units)
    identity = None if local else owner_identity()
    if args.command == "preflight":
        print("PREFLIGHT_OK", classify(root, files), identity[0] if identity else "LOCAL")
        return
    if not local and os.geteuid() != 0:
        fail("ROOT_REQUIRED")
    if args.command == "apply":
        if classify(root, files) == "INSTALLED":
            print("APPLY_OK ALREADY_INSTALLED")
            return
        backup_files(root, files, backup, dropin)
        try:
            copy_payload(root, files)
            write_dropin(dropin)
            if not local:
                restart_control()
                if owner_identity()[0] != identity[0]:
                    fail("OWNER_IDENTITY_CHANGED")
        except BaseException:
            restore_backup(root, backup, dropin)
            raise
        print("APPLY_OK", identity[0] if identity else "LOCAL")
        return
    if not backup.is_dir():
        fail("REFUSE_MISSING_BACKUP")
    restore_backup(root, backup, dropin)
    if not local:
        restart_control()
        if owner_identity()[0] != identity[0]:
            fail("OWNER_IDENTITY_CHANGED")
    print("ROLLBACK_OK", identity[0] if identity else "LOCAL")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
