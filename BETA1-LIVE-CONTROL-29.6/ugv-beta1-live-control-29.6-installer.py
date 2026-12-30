#!/usr/bin/env python3
"""UGV Beta 1.0 LIVE Control 29.6 upgrade on the existing control stack.

Commands: verify | preflight | apply | status | rollback

Upgrades `/opt/ugv-beta1-control` to Gateway LIVE mission bridge integration.
Does not reinstall Owner 29.5, Combined 29.4, or Gateway 29.4 payloads.
Does not restart Owner or enable TX. Codex admits BETA1_LIVE_COMMANDS on site.
"""
from __future__ import annotations

import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time
import urllib.request

ROOT = Path("/opt/ugv-beta1-control")
DATA = Path("/var/lib/ugv-beta1-control")
BACKEND = "ugv-beta1-control-backend.service"
FRONTEND = "ugv-beta1-control-frontend.service"
OWNER = "ugv-hmi.service"
DROPIN = Path("/etc/systemd/system/ugv-beta1-control-backend.service.d/live-gateway-29.6.conf")
BACKUP = Path("/var/tmp/ugv-beta1-live-control-29.6-backup")
MANIFEST = ROOT / "live-control-29.6.json"
MARKERS = (
    "install_mission_api",
    "gateway_live_from_env",
    "nav_boot_reader",
    "LiveBridge",
)


def run(*args):
    subprocess.run(args, check=True)


def owner_identity():
    def show(prop):
        return subprocess.check_output(
            ["systemctl", "show", OWNER, "-p", prop, "--value"], text=True,
        ).strip()

    pid = int(show("MainPID") or "0")
    if pid <= 1 or show("ActiveState") != "active":
        raise RuntimeError("REFUSE_OWNER_STATE")
    return pid


def installed_markers():
    start = (ROOT / "BETA1-LIVE-CONTROL/start_backend.py").read_text(encoding="utf-8")
    if not all(marker in start for marker in MARKERS):
        raise RuntimeError("REFUSE_MISSING_29_6_MARKERS")
    live_sock = Path("/run/ugv-command/live.sock")
    if not live_sock.exists():
        raise RuntimeError("REFUSE_MISSING_LIVE_SOCKET")


def preflight(payload_entries):
    if not ROOT.is_dir():
        raise RuntimeError(f"REFUSE_MISSING_ROOT {ROOT}")
    if not (ROOT / "BETA1-LIVE-CONTROL/start_backend.py").is_file():
        raise RuntimeError("REFUSE_MISSING_PRIOR_LIVE_CONTROL")
    for name in payload_entries:
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise RuntimeError(f"REFUSE_PAYLOAD_PATH {name}")
    run("systemctl", "is-active", "--quiet", BACKEND)
    run("systemctl", "is-active", "--quiet", FRONTEND)
    return owner_identity()


def dropin_text():
    return """[Service]
# Gateway LIVE 29.4 IPC (Codex sets UID/GID in operator.env)
Environment=BETA1_LIVE_GATEWAY=1
Environment=BETA1_LIVE_SOCKET=/run/ugv-command/live.sock
# Physical motion remains off until Codex sets:
# Environment=BETA1_LIVE_COMMANDS=1
# Environment=BETA1_LIVE_PROTECTIVE=1
"""


def operator_token():
    env_path = Path("/etc/ugv-beta1/operator.env")
    if not env_path.is_file():
        raise RuntimeError("REFUSE_MISSING_OPERATOR_ENV")
    for line in env_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("BETA_OPERATOR="):
            token = line.split("=", 1)[1].strip().strip('"').strip("'")
            if token:
                return token
    raise RuntimeError("REFUSE_MISSING_OPERATOR_TOKEN")


def health(identity):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    headers = {"Authorization": "Bearer " + operator_token()}
    for _ in range(25):
        if owner_identity() != identity:
            raise RuntimeError("OWNER_IDENTITY_CHANGED")
        try:
            request = urllib.request.Request(
                "http://127.0.0.1:5053/api/beta1/state", headers=headers, method="GET")
            with client.open(request, timeout=1) as response:
                state = json.load(response)
            if (state.get("transport") == "LIVE_CONTROL"
                    and state.get("motion_ready") is False
                    and state.get("ack") is None):
                return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(1)
    raise RuntimeError("CONTROL_HEALTH_FAILED")


def apply_files(entries):
    BACKUP.mkdir(parents=True, exist_ok=True)
    fingerprints = {}
    backup_hashes = {}
    for name, content in entries.items():
        dest = ROOT / name
        if dest.is_file():
            rel = Path(name)
            backup_path = BACKUP / rel
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dest, backup_path)
            backup_hashes[name] = hashlib.sha256(backup_path.read_bytes()).hexdigest()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        fingerprints[name] = hashlib.sha256(content).hexdigest()
    DROPIN.parent.mkdir(parents=True, exist_ok=True)
    if DROPIN.is_file():
        shutil.copy2(DROPIN, BACKUP / "live-gateway-29.6.conf")
        backup_hashes["systemd/live-gateway-29.6.conf"] = hashlib.sha256(
            (BACKUP / "live-gateway-29.6.conf").read_bytes()).hexdigest()
    DROPIN.write_text(dropin_text(), encoding="ascii")
    fingerprints["systemd/live-gateway-29.6.conf"] = hashlib.sha256(
        DROPIN.read_bytes()).hexdigest()
    MANIFEST.write_text(json.dumps(fingerprints, indent=2, sort_keys=True), encoding="utf-8")
    (BACKUP / "BACKUP-MANIFEST.json").write_text(
        json.dumps(backup_hashes, indent=2, sort_keys=True), encoding="utf-8")
    run("systemctl", "daemon-reload")
    run("systemctl", "restart", BACKEND, FRONTEND)
    return fingerprints


def rollback_files():
    backup_manifest = BACKUP / "BACKUP-MANIFEST.json"
    if not backup_manifest.is_file():
        raise RuntimeError("REFUSE_NO_BACKUP_MANIFEST")
    recorded = json.loads(backup_manifest.read_text(encoding="utf-8"))
    for name, digest in recorded.items():
        if name == "systemd/live-gateway-29.6.conf":
            continue
        backup = BACKUP / name
        dest = ROOT / name
        if not backup.is_file():
            raise RuntimeError(f"REFUSE_MISSING_BACKUP {name}")
        data = backup.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError(f"REFUSE_BACKUP_DIGEST {name}")
        dest.write_bytes(data)
    DROPIN.unlink(missing_ok=True)
    MANIFEST.unlink(missing_ok=True)
    run("systemctl", "daemon-reload")
    run("systemctl", "restart", BACKEND, FRONTEND)


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    blob = base64.b64decode("@PAYLOAD@", validate=True)
    if hashlib.sha256(blob).hexdigest() != "@DIGEST@":
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    entries = {}
    for name, data in json.loads(blob).items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
            raise RuntimeError("REFUSE_PAYLOAD_PATH")
        entries[name] = base64.b64decode(data, validate=True)
        if path.suffix == ".py":
            compile(entries[name], name, "exec")
    if args.verify:
        print("PAYLOAD_OK", len(entries))
        return
    if args.status:
        run("systemctl", "show", BACKEND, FRONTEND, OWNER, "-p", "Id", "-p", "ActiveState", "-p", "MainPID")
        if MANIFEST.is_file():
            print("MANIFEST_PRESENT")
        else:
            print("MANIFEST_ABSENT")
        return
    if (os.geteuid() or platform.machine() != "aarch64"
            or b"Raspberry Pi 5" not in Path("/proc/device-tree/model").read_bytes()
            or not re.search(r'(?m)^VERSION_ID="?13"?$', Path("/etc/os-release").read_text())):
        raise RuntimeError("REFUSE_TARGET")
    if args.preflight:
        identity = preflight(entries)
        live_sock = Path("/run/ugv-command/live.sock")
        if not live_sock.exists():
            raise RuntimeError("REFUSE_MISSING_LIVE_SOCKET")
        print("PREFLIGHT_OK", identity)
        return
    with Path("/run/lock/ugv-beta1-live-control.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        identity = preflight(entries)
        if args.apply:
            live_sock = Path("/run/ugv-command/live.sock")
            if not live_sock.exists():
                raise RuntimeError("REFUSE_MISSING_LIVE_SOCKET")
            apply_files(entries)
            health(identity)
            installed_markers()
            print("APPLY_OK", identity)
        else:
            rollback_files()
            if owner_identity() != identity:
                raise RuntimeError("OWNER_IDENTITY_CHANGED")
            print("ROLLBACK_OK", identity)


if __name__ == "__main__":
    main()