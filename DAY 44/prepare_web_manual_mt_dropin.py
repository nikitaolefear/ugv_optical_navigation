#!/usr/bin/env python3
"""Switch Owner drop-in HOLD-only ↔ WEB MANUAL for Motor Test (no TX).

Requires root and --i-have-live-admission. Does not enable ExternalNav TX,
ARM, or Motor Test itself. Restores current-hold-only on --restore.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
UNIT = "ugv-hmi.service"
BOOT = Path("/proc/sys/kernel/random/boot_id")


def blocked(msg: str) -> None:
    raise SystemExit(f"DROPIN_BLOCKED: {msg}")


def write_dropin(data: bytes, meta) -> None:
    with tempfile.TemporaryDirectory(dir=DROPIN.parent) as scratch:
        staged = Path(scratch) / DROPIN.name
        staged.write_bytes(data)
        os.chown(staged, meta.st_uid, meta.st_gid)
        os.chmod(staged, meta.st_mode & 0o777)
        os.replace(staged, DROPIN)


def restart() -> None:
    subprocess.check_call(["systemctl", "daemon-reload"], timeout=10)
    subprocess.check_call(["systemctl", "restart", UNIT], timeout=30)
    time.sleep(2)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("arm-web-manual", "restore-hold-only"))
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    args = parser.parse_args(argv)
    if os.geteuid() != 0:
        blocked("root required")
    if not args.i_have_live_admission:
        blocked("live admission required")

    boot = BOOT.read_text().strip()
    original = DROPIN.read_bytes()
    meta = DROPIN.stat()
    hold = b"  --functional-brake-boot-id current-hold-only"
    if args.action == "arm-web-manual":
        if original.count(hold) != 1 or b"--isolated-brake-cycle" in original:
            blocked("unexpected HOLD-only drop-in")
        if b"--externalnav-tx" in original:
            blocked("TX already present")
        temporary = original.replace(
            hold,
            b"  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\\n"
            b"  --functional-brake-boot-id " + boot.encode(),
        )
        backup = Path(tempfile.mkdtemp(prefix="ugv-day44-mt-dropin.", dir="/var/lib"))
        (backup / "original.conf").write_bytes(original)
        print(f"backup={backup}")
        write_dropin(temporary, meta)
        restart()
        print("WEB_MANUAL_READY")
        return 0

    # restore
    if (
        b"current-hold-only" in original
        and b"VESC_ISOLATED_WEB_MANUAL" not in original
        and b"--externalnav-tx" not in original
    ):
        print("ALREADY_HOLD_ONLY")
        return 0
    # Prefer sibling backup if operator kept one; otherwise rewrite from known HOLD template pieces.
    if hold not in original and (
        b"VESC_ISOLATED_WEB_MANUAL" in original or b"--externalnav-tx" in original
    ):
        restored = original.replace(
            b"  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\\n"
            b"  --functional-brake-boot-id " + boot.encode(),
            hold,
        )
        if b"current-hold-only" not in restored:
            # boot may have been embedded; strip isolated line and force current-hold-only
            lines = original.decode().splitlines(True)
            out = []
            for line in lines:
                if "isolated-brake-cycle" in line:
                    continue
                if "functional-brake-boot-id" in line:
                    out.append("  --functional-brake-boot-id current-hold-only\n")
                else:
                    out.append(line)
            restored = "".join(out).encode()
        # HOLD-only auto mode requires observe-only, not TX.
        restored = restored.replace(b"--externalnav-tx", b"--externalnav-observe-only")
        write_dropin(restored, meta)
        restart()
        print("HOLD_ONLY_RESTORED")
        return 0
    blocked("cannot restore drop-in safely")


if __name__ == "__main__":
    raise SystemExit(main())
