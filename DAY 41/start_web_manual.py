"""Candidate launcher for one admitted VESC_ISOLATED_WEB_MANUAL window.

This is the same boot-local HOLD-only command as start_hold_only.py, plus the
existing Owner selector. It is not installed by this preparation. The current
production launcher still starts HOLD-only and cannot select WEB MANUAL.
"""
import argparse
import os
from pathlib import Path
import stat
from uuid import UUID

PYTHON = "/opt/ugv-disarm/venv-owner/bin/python"
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
SERVICE = "VESC_ISOLATED_WEB_MANUAL"


def check_inhibit(path):
    parent = path.parent.lstat()
    marker = path.lstat()
    if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != 0 or parent.st_mode & 0o022
            or not stat.S_ISREG(marker.st_mode) or marker.st_uid != 0 or marker.st_mode & 0o022):
        raise ValueError("WEB MANUAL requires the trusted inhibit marker")


def owner_command(gateway_uid, rpc_gid):
    check_inhibit(INHIBIT)
    boot_id = BOOT_ID.read_text(encoding="ascii").strip()
    if str(UUID(boot_id)) != boot_id or UUID(boot_id).int == 0:
        raise ValueError("Invalid kernel boot ID")
    if not all(type(value) is int and 0 < value < 2**32 - 1 for value in (gateway_uid, rpc_gid)):
        raise ValueError("Invalid gateway UID or Owner RPC GID")
    return [
        PYTHON, "-u", "-m", "stop_latch_test.hold_runner",
        "--journal", "/home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl",
        "--web-disarm-socket", "/run/ugv-pixhawk-control/backend.sock",
        "--web-disarm-db", "/var/lib/ugv-pixhawk/disarm.sqlite3",
        "--web-disarm-client-uid", str(gateway_uid),
        "--web-disarm-client-gid", str(rpc_gid),
        "--inhibit-file", str(INHIBIT),
        "--externalnav-observe-only", "--observe-brake-pwm", "--brake-hold-only",
        "--isolated-brake-cycle", SERVICE,
        "--functional-brake-boot-id", boot_id,
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("gateway_uid", type=int)
    parser.add_argument("rpc_gid", type=int)
    args = parser.parse_args()
    try:
        command = owner_command(args.gateway_uid, args.rpc_gid)
        os.execv(command[0], command)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"WEB MANUAL launcher: {exc}\n")


if __name__ == "__main__":
    main()
