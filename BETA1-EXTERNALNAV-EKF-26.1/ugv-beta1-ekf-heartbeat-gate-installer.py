#!/usr/bin/env python3
"""UGV Beta 1.0 local EKF heartbeat-gate installer.

Commands: verify | preflight | apply | status | rollback
Aligns local_ekf_safe heartbeat freshness with the existing Owner 1.5 s gate.
Does not restart Owner, enable TX, ARM, RELEASE, START, or change Pixhawk.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import urllib.request

REL = "owner/stop_latch_test/hold_runner.py"
BASELINE_SHA256 = "f454756f08105903e80254fda5a0fcc70707197ca9936d4b389666c5f482e7d3"
PATCHED_SHA256 = "e64eda9c06baa2d4ad249bff2005e022711ba8444a81dd288f3c25f55f0e27ca"
OLD = "and 0 <= now - hb[0] < 1 and (hb[1].autopilot, hb[1].type) == (3, 10)"
NEW = "and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)"
DEFAULT_PAYLOAD = Path("/var/lib/ugv-day30-4e59f5a/payload")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-ekf-heartbeat-gate-backup")
API = "http://127.0.0.1:8084/api/externalnav"
KEEP = (
    "hb[1].custom_mode == 4 and not hb[1].base_mode & 128",
    "brake is not None and brake.hold_only",
    "os.path.isfile(args.inhibit_file) and guarded.policy.blocked()",
    "stop_state.stop_latch and not stop_state.reasons",
    "BLOCKED_EKF_SAFETY_CHANGED",
)


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path):
    return digest(path.read_bytes()) if path.is_file() else None


def target(root: Path) -> Path:
    return root / REL


def classify(path: Path) -> str:
    current = file_digest(path)
    if current == PATCHED_SHA256:
        return "INSTALLED"
    if current == BASELINE_SHA256:
        return "BASELINE"
    return "MISMATCH"


def patched_bytes(baseline: bytes) -> bytes:
    text = baseline.decode("utf-8")
    if text.count(OLD) != 1:
        fail("REFUSE_PATCH_SITE")
    if NEW in text:
        fail("REFUSE_ALREADY_PATCHED_TEXT")
    for token in KEEP:
        if token == "BLOCKED_EKF_SAFETY_CHANGED":
            continue
        if token not in text:
            fail("REFUSE_SAFETY_TOKEN_MISSING " + token)
    out = text.replace(OLD, NEW, 1).encode("utf-8")
    if digest(out) != PATCHED_SHA256:
        fail("REFUSE_PATCHED_SHA256")
    return out


def read_api():
    try:
        with urllib.request.urlopen(API, timeout=2) as resp:
            return json.load(resp)
    except Exception as exc:
        return {"_error": type(exc).__name__}


def cmd_verify():
    print("VERIFY_OK")
    print("BASELINE", BASELINE_SHA256)
    print("PATCHED", PATCHED_SHA256)
    print("GATE", NEW)
    print("NO_INSTALL")
    print("OWNER_RESTART_NOT_PERFORMED")


def cmd_preflight(root: Path, backup: Path):
    path = target(root)
    state = classify(path)
    print("PAYLOAD", root)
    print("FILE", path)
    print("HASH", file_digest(path))
    print("STATE", state)
    api = read_api()
    if "_error" in api:
        print("API_UNAVAILABLE", api["_error"])
    else:
        print("API tx_enabled=%s sent=%s" % (api.get("tx_enabled"), api.get("sent")))
        if api.get("tx_enabled") is True:
            fail("REFUSE_TX_ENABLED")
    if state == "MISMATCH":
        fail("REFUSE_LIVE_HASH_MISMATCH")
    if state == "BASELINE":
        patched_bytes(path.read_bytes())
    print("PREFLIGHT_OK")
    print("BACKUP", backup)
    print("OWNER_RESTART_NOT_PERFORMED")
    print("TX_UNCHANGED")


def _write_atomic(path: Path, data: bytes):
    tmp = path.with_name(path.name + ".ekfhb-tmp")
    tmp.write_bytes(data)
    mode = path.stat().st_mode if path.exists() else 0o644
    os.chmod(tmp, stat.S_IMODE(mode) or 0o644)
    os.replace(tmp, path)


def cmd_apply(root: Path, backup: Path):
    cmd_preflight(root, backup)
    path = target(root)
    state = classify(path)
    if state == "INSTALLED":
        print("APPLY_OK already installed; Owner not restarted")
        return
    baseline = path.read_bytes()
    if digest(baseline) != BASELINE_SHA256:
        fail("REFUSE_LIVE_HASH_MISMATCH")
    patched = patched_bytes(baseline)
    backup.mkdir(parents=True, exist_ok=True)
    dest = backup / REL
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)
    if file_digest(dest) != BASELINE_SHA256:
        fail("REFUSE_BACKUP_HASH")
    try:
        _write_atomic(path, patched)
        if file_digest(path) != PATCHED_SHA256:
            raise RuntimeError("post-apply hash mismatch")
    except Exception:
        shutil.copy2(dest, path)
        raise
    print("APPLY_OK hold_runner heartbeat gate 1.5s; Owner not restarted; TX unchanged")
    print("NOTE change appears after a separately admitted Owner restart")


def cmd_status(root: Path, backup: Path):
    path = target(root)
    print("STATE", classify(path))
    print("HASH", file_digest(path))
    print("BACKUP_PRESENT", (backup / REL).is_file())
    if (backup / REL).is_file():
        print("BACKUP_HASH", file_digest(backup / REL))
    api = read_api()
    print("API", json.dumps(api, ensure_ascii=False, default=str)[:2000])
    print("OWNER_RESTART_NOT_PERFORMED")


def cmd_rollback(root: Path, backup: Path):
    src = backup / REL
    if file_digest(src) != BASELINE_SHA256:
        fail("REFUSE_BACKUP_HASH")
    shutil.copy2(src, target(root))
    if file_digest(target(root)) != BASELINE_SHA256:
        fail("ROLLBACK_HASH_MISMATCH")
    print("ROLLBACK_OK baseline restored; Owner not restarted")


def main():
    parser = argparse.ArgumentParser(description="EKF heartbeat-gate installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args.payload, args.backup)
        return
    if args.command == "apply":
        cmd_apply(args.payload, args.backup)
        return
    if args.command == "status":
        cmd_status(args.payload, args.backup)
        return
    cmd_rollback(args.payload, args.backup)


if __name__ == "__main__":
    main()
