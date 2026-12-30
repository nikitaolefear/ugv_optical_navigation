#!/bin/sh
exec python3 -I - "$@" <<'PY'
import argparse
import fcntl
import os
from pathlib import Path
import subprocess

units = ("ugv-beta1-control-backend.service", "ugv-beta1-control-frontend.service")
root = Path("/etc/systemd/system")
wants = root / "multi-user.target.wants"
links = {wants / name: "../" + name for name in units}


def ctl(*args):
    return subprocess.check_output(("systemctl", *args), text=True).strip()


def preflight():
    for name in units:
        if ctl("show", "-p", "FragmentPath", "--value", name) != str(root / name):
            raise RuntimeError(f"UNEXPECTED_UNIT {name}")
        if ctl("show", "-p", "WorkingDirectory", "--value", name) != "/opt/ugv-beta1-control":
            raise RuntimeError(f"UNEXPECTED_WORKING_DIRECTORY {name}")
    if wants.is_symlink() or not wants.is_dir():
        raise RuntimeError(f"UNEXPECTED_WANTS_DIRECTORY {wants}")
    for path, target in links.items():
        if os.path.lexists(path) and (not path.is_symlink() or os.readlink(path) != target):
            raise RuntimeError(f"UNEXPECTED_EXISTING_LINK {path}")


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    if args.verify:
        print("SCRIPT_OK; compare SHA256 separately")
        return
    if args.status:
        for path, target in links.items():
            print(path.name, "BOOT_LINK_PRESENT" if path.is_symlink() and os.readlink(path) == target
                  else "NO_MANAGED_BOOT_LINK")
        print(ctl("show", "-p", "Id", "-p", "ActiveState", *units))
        return
    if args.preflight:
        preflight()
        if any(os.path.lexists(path) for path in links):
            raise RuntimeError("BOOT_LINK_ALREADY_PRESENT")
        print("PREFLIGHT_OK")
        return
    if os.geteuid() != 0:
        raise RuntimeError("ROOT_REQUIRED")
    with open("/run/lock/ugv-beta1-live-control.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        preflight()
        if args.apply:
            if any(os.path.lexists(path) for path in links):
                raise RuntimeError("BOOT_LINK_ALREADY_PRESENT")
            initially_inactive = [
                name for name in units
                if ctl("show", "-p", "ActiveState", "--value", name) in ("inactive", "failed")
            ]
            added = []
            starting = False
            try:
                for path, target in links.items():
                    path.symlink_to(target)
                    added.append(path)
                ctl("daemon-reload")
                starting = True
                ctl("start", *units)
            except BaseException:
                for path in added:
                    path.unlink()
                ctl("daemon-reload")
                if starting and initially_inactive:
                    ctl("stop", *reversed(initially_inactive))
                raise
        else:
            for path in links:
                path.unlink(missing_ok=True)
            ctl("daemon-reload")
        print("APPLY_OK" if args.apply else "ROLLBACK_OK")


if __name__ == "__main__":
    main()
PY
