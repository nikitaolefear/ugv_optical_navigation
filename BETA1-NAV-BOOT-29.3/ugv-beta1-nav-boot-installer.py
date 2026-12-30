#!/usr/bin/env python3
"""UGV Beta 1.0 navigation-boot installer.

Commands: verify | preflight | apply | status | rollback
Confirms SRC2 from a fresh observer sample after ACK.
Adds GET /api/nav-boot.
Keeps the published local EKF heartbeat gate at 1.5 s.
Does not restart Owner, enable TX, ARM, RELEASE, START, or change Pixhawk.
Does not write alignment_verified.
Does not install itself; Codex performs physical apply.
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

HERE = Path(__file__).resolve().parent
PAYLOAD_SRC = HERE / "payload" / "owner" / "stop_latch_test"
DEFAULT_PAYLOAD = Path("/var/lib/ugv-day30-4e59f5a/payload")
DEFAULT_BACKUP = Path("/var/tmp/ugv-beta1-nav-boot-backup")
API = "http://127.0.0.1:8084/api/externalnav"
HEARTBEAT_OLD = "and 0 <= now - hb[0] < 1 and (hb[1].autopilot, hb[1].type) == (3, 10)"
HEARTBEAT_NEW = "and 0 <= now - hb[0] < 1.5 and (hb[1].autopilot, hb[1].type) == (3, 10)"
DIAG_BASELINE_SHA256 = "adc044562fd4c7810cdbfe37171bcd82e8f08d4c336b4703ab50b901804c11db"
HOLD_ALIGN_OLD = (
    "        page_app.add_url_rule('/api/alignment-status', 'alignment_status', alignment_reason, methods=['GET'])\n"
    "        nav.start()\n"
)
HOLD_ALIGN_NEW = (
    "        page_app.add_url_rule('/api/alignment-status', 'alignment_status', alignment_reason, methods=['GET'])\n"
    "        from stop_latch_test.nav_boot import evaluate_nav_boot\n"
    "\n"
    "        def nav_boot_status():\n"
    "            from pathlib import Path as _BootPath\n"
    "            record, reason = alignment_status()\n"
    "            boot_id = _BootPath('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()\n"
    "            return jsonify(evaluate_nav_boot(\n"
    "                diagnostics=diagnostics.snapshot(),\n"
    "                nav=nav.snapshot(),\n"
    "                alignment={'alignment_verified': bool(record), 'reason': reason},\n"
    "                boot_id=boot_id,\n"
    "            ))\n"
    "        page_app.add_url_rule('/api/nav-boot', 'nav_boot', nav_boot_status, methods=['GET'])\n"
    "        nav.start()\n"
)
DIAG_MARKERS = (
    "WAIT_SRC2_READBACK",
    "SRC2_SOURCE_SET_CONFIRMED",
    "BLOCKED_SRC2_SOURCE_UNCONFIRMED",
    "ekf_source_set",
)
HOLD_MARKERS = ("/api/nav-boot", "evaluate_nav_boot", HEARTBEAT_NEW)
KEEP_HOLD = (
    "hb[1].custom_mode == 4 and not hb[1].base_mode & 128",
    "current-hold-only",
    HEARTBEAT_NEW,
)


def fail(message, code=2):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(path: Path):
    return digest(path.read_bytes()) if path.is_file() else None


def lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def find_one(root: Path, relatives):
    for rel in relatives:
        path = root / rel
        if path.is_file():
            return path
    return None


def owner_dir(payload: Path) -> Path:
    hold = find_one(payload, (
        "owner/stop_latch_test/hold_runner.py",
        "stop_latch_test/hold_runner.py",
    ))
    if hold is None:
        fail("REFUSE_MISSING hold_runner")
    return hold.parent


def targets(payload: Path):
    folder = owner_dir(payload)
    return {
        "hold_runner": folder / "hold_runner.py",
        "diagnostics": folder / "diagnostics.py",
        "ekf_source_set": folder / "ekf_source_set.py",
        "nav_boot": folder / "nav_boot.py",
    }


def src_text(name: str) -> str:
    return (PAYLOAD_SRC / (name + ".py")).read_text(encoding="utf-8")


def is_installed(name: str, text: str) -> bool:
    if name == "diagnostics":
        return all(token in text for token in DIAG_MARKERS) and "SRC2_ACK_ACCEPTED_SOURCE_UNVERIFIED" not in text
    if name == "hold_runner":
        return all(token in text for token in HOLD_MARKERS)
    if name in ("ekf_source_set", "nav_boot"):
        return text == src_text(name)
    return False


def patch_diagnostics(text: str, current_hash: str) -> str:
    text = lf(text)
    if is_installed("diagnostics", text):
        return text
    if current_hash != DIAG_BASELINE_SHA256:
        fail("REFUSE_LIVE_HASH_MISMATCH diagnostics")
    patched = lf(src_text("diagnostics"))
    if not is_installed("diagnostics", patched):
        fail("REFUSE_PAYLOAD_DIAGNOSTICS")
    return patched


def patch_hold_runner(text: str) -> str:
    text = lf(text)
    if HEARTBEAT_OLD in text:
        if text.count(HEARTBEAT_OLD) != 1:
            fail("REFUSE_PATCH_SITE heartbeat")
        text = text.replace(HEARTBEAT_OLD, HEARTBEAT_NEW, 1)
    if HEARTBEAT_NEW not in text:
        fail("REFUSE_HEARTBEAT_GATE_MISSING")
    if is_installed("hold_runner", text):
        return text
    if text.count(HOLD_ALIGN_OLD) != 1:
        fail("REFUSE_PATCH_SITE hold_nav_boot")
    text = text.replace(HOLD_ALIGN_OLD, HOLD_ALIGN_NEW, 1)
    for token in KEEP_HOLD:
        if token not in text:
            fail("REFUSE_SAFETY_TOKEN_MISSING " + token)
    return text


def planned(files):
    out = {}
    for name, path in files.items():
        if name in ("ekf_source_set", "nav_boot"):
            src = src_text(name)
            current = path.read_text(encoding="utf-8") if path.is_file() else None
            out[name] = {
                "path": path,
                "current": current,
                "patched": src,
                "needed": current != src,
                "missing": not path.is_file(),
            }
            continue
        if not path.is_file():
            fail("REFUSE_MISSING " + name)
        text = path.read_text(encoding="utf-8")
        if name == "diagnostics":
            patched = patch_diagnostics(text, file_digest(path))
        elif name == "hold_runner":
            patched = patch_hold_runner(text)
        else:
            fail("REFUSE_UNKNOWN_TARGET " + name)
        out[name] = {
            "path": path,
            "current": text,
            "patched": patched,
            "needed": lf(text) != lf(patched),
            "missing": False,
        }
    return out


def classify(plan) -> str:
    needed = [row for row in plan.values() if row.get("needed")]
    installed = [
        name for name, row in plan.items()
        if row.get("current") and is_installed(name, lf(row.get("patched") or row.get("current") or ""))
    ]
    if not needed and len(installed) == len(plan):
        return "INSTALLED"
    return "BASELINE"


def read_api():
    try:
        with urllib.request.urlopen(API, timeout=2) as resp:
            return json.load(resp)
    except Exception as exc:
        return {"_error": type(exc).__name__}


def cmd_verify():
    diag = src_text("diagnostics")
    hold = src_text("hold_runner")
    if not is_installed("diagnostics", diag):
        fail("VERIFY_FAIL diagnostics payload")
    if HEARTBEAT_NEW not in hold:
        fail("VERIFY_FAIL heartbeat")
    if "WAIT_SRC2_READBACK" not in diag:
        fail("VERIFY_FAIL readback")
    print("VERIFY_OK")
    print("SRC2_CONFIRM", "fresh S3SRC1 1 after ACK")
    print("GATE", HEARTBEAT_NEW)
    print("ALIGNMENT_WRITE", "none")
    print("NO_INSTALL")
    print("OWNER_RESTART_NOT_PERFORMED")
    print("PI_UNCHANGED")


def cmd_preflight(payload: Path, backup: Path, *, local=False):
    files = targets(payload)
    plan = planned(files)
    print("PAYLOAD", payload)
    for name, row in plan.items():
        path = row.get("path")
        print("FILE", name, path, "MISSING" if row.get("missing") else file_digest(path))
    if not local:
        api = read_api()
        if "_error" in api:
            print("API_UNAVAILABLE", api["_error"])
        else:
            print("API tx_enabled=%s sent=%s" % (api.get("tx_enabled"), api.get("sent")))
            if api.get("tx_enabled") is True:
                fail("REFUSE_TX_ENABLED")
    print("STATE", classify(plan))
    print("PREFLIGHT_OK")
    print("BACKUP", backup)
    print("OWNER_RESTART_NOT_PERFORMED")
    print("TX_UNCHANGED")
    return plan


def _write_atomic(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".navboot-tmp")
    tmp.write_bytes(data)
    mode = path.stat().st_mode if path.exists() else 0o644
    os.chmod(tmp, stat.S_IMODE(mode) or 0o644)
    os.replace(tmp, path)


def cmd_apply(payload: Path, backup: Path, *, local=False):
    plan = cmd_preflight(payload, backup, local=local)
    if classify(plan) == "INSTALLED" and not any(row.get("needed") for row in plan.values()):
        print("APPLY_OK already installed; Owner not restarted")
        return
    backup.mkdir(parents=True, exist_ok=True)
    written = []
    try:
        for name, row in plan.items():
            path = Path(row["path"])
            dest = backup / name
            if path.is_file():
                shutil.copy2(path, dest)
            else:
                dest.write_bytes(b"")
                (backup / (name + ".absent")).write_text("1", encoding="utf-8")
            data = lf(row["patched"]).encode("utf-8")
            _write_atomic(path, data)
            written.append((path, dest, name))
            if not is_installed(name, path.read_text(encoding="utf-8")):
                raise RuntimeError("post-apply marker missing " + name)
        hold = Path(plan["hold_runner"]["path"])
        if HEARTBEAT_NEW not in hold.read_text(encoding="utf-8"):
            raise RuntimeError("heartbeat gate lost")
    except Exception:
        for path, dest, name in written:
            absent = backup / (name + ".absent")
            if absent.is_file():
                if path.exists():
                    path.unlink()
            elif dest.is_file():
                shutil.copy2(dest, path)
        raise
    print("APPLY_OK SRC2 readback and nav-boot installed; Owner not restarted; TX unchanged")
    print("NOTE change appears after a separately admitted Owner restart")
    print("HEARTBEAT_GATE_1_5_PRESERVED")
    print("ALIGNMENT_VERIFIED_NOT_WRITTEN")


def cmd_status(payload: Path, backup: Path):
    plan = planned(targets(payload))
    print("STATE", classify(plan))
    for name, row in plan.items():
        path = row.get("path")
        print("HASH", name, file_digest(path) if path and Path(path).is_file() else None)
    print("BACKUP_PRESENT", backup.is_dir())
    print("OWNER_RESTART_NOT_PERFORMED")


def cmd_rollback(payload: Path, backup: Path):
    files = targets(payload)
    if not backup.is_dir():
        fail("REFUSE_BACKUP_MISSING")
    hold = files.get("hold_runner")
    backup_hold = backup / "hold_runner"
    if hold is not None and Path(hold).is_file() and backup_hold.is_file():
        current = Path(hold).read_text(encoding="utf-8")
        previous = backup_hold.read_text(encoding="utf-8")
        if "MOTION_OPERATIONS" in current and "MOTION_OPERATIONS" not in previous:
            fail("REFUSE_ROLLBACK_WOULD_DROP_MISSION_IPC")
        if "LIVE START is MOTION_START" in current and "LIVE START is MOTION_START" not in previous:
            fail("REFUSE_ROLLBACK_WOULD_DROP_MISSION_IPC")
    for name, path in files.items():
        src = backup / name
        absent = backup / (name + ".absent")
        if absent.is_file():
            if path.exists():
                path.unlink()
            continue
        if not src.is_file():
            fail("REFUSE_BACKUP_HASH " + name)
        shutil.copy2(src, path)
    print("ROLLBACK_OK baseline restored; Owner not restarted")
    print("PI_RESTART_NOT_PERFORMED")


def main():
    parser = argparse.ArgumentParser(description="Navigation boot installer")
    parser.add_argument("command", choices=("verify", "preflight", "apply", "status", "rollback"))
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD)
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--local", action="store_true", help="Skip Pi API checks for offline tests")
    args = parser.parse_args()
    if args.command == "verify":
        cmd_verify()
        return
    if args.command == "preflight":
        cmd_preflight(args.payload, args.backup, local=args.local)
        return
    if args.command == "apply":
        cmd_apply(args.payload, args.backup, local=args.local)
        return
    if args.command == "status":
        cmd_status(args.payload, args.backup)
        return
    cmd_rollback(args.payload, args.backup)


if __name__ == "__main__":
    main()
