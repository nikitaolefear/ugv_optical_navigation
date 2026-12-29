import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import time
import urllib.request

ROOT = Path("/opt/ugv-beta1-control")
LOCK = Path("/run/lock/ugv-beta1-live-control.lock")
UNITS = ("ugv-beta1-control-backend.service", "ugv-beta1-control-frontend.service")


def systemctl(*args):
    return subprocess.check_output(("systemctl", *args), text=True).strip()


def load():
    blob = base64.b64decode("@PAYLOAD@", validate=True)
    if hashlib.sha256(blob).hexdigest() != "@DIGEST@":
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    entries = {}
    for name, pair in json.loads(blob).items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
            raise RuntimeError("INVALID_PAYLOAD_PATH")
        entries[path] = tuple(base64.b64decode(value, validate=True) for value in pair)
        if path.suffix == ".py":
            for content in entries[path]:
                compile(content, name, "exec")
    return entries


def layout(entries):
    states = {}
    for relative, (before, after) in entries.items():
        path = ROOT / relative
        for directory in path.parents:
            info = directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise RuntimeError(f"UNSAFE_DIRECTORY {directory}")
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError(f"UNSAFE_FILE {path}")
        content = path.read_bytes()
        if content == after:
            states[relative] = 1
        elif content == before:
            states[relative] = 0
        else:
            raise RuntimeError(f"UNRECOGNIZED_FILE {path}")
    return states


def check_units(require_active):
    for unit in UNITS:
        if systemctl("show", "-p", "WorkingDirectory", "--value", unit) != str(ROOT):
            raise RuntimeError(f"UNEXPECTED_UNIT {unit}")
        if require_active and systemctl("is-active", unit) != "active":
            raise RuntimeError(f"INACTIVE_UNIT {unit}")


def replace(path, content):
    info = path.stat()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            os.fchown(file.fileno(), info.st_uid, info.st_gid)
            os.fchmod(file.fileno(), stat.S_IMODE(info.st_mode))
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def health():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last_error = None
    for _ in range(20):
        try:
            with opener.open("http://127.0.0.1:8767/api/beta1/state", timeout=1) as response:
                state = json.load(response)
            permissions = state["command_permissions"]
            if not (state["transport"] == "LIVE_CONTROL"
                    and state["deployment"]["commands_blocked"] is True
                    and state["motion_ready"] is False
                    and state["protective_command_available"] is False
                    and permissions and all(p.get("allowed") is False for p in permissions.values())):
                raise ValueError("STOPPED_CONTRACT_NOT_CONFIRMED")
            return
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            last_error = error
            time.sleep(.5)
    raise RuntimeError("LIVE_CONTROL_HEALTH_FAILED") from last_error


def change(entries, states, target):
    try:
        for name, current in states.items():
            if current != target:
                replace(ROOT / name, entries[name][target])
        systemctl("restart", *UNITS)
        health()
    except BaseException:
        for name, current in states.items():
            if current != target:
                replace(ROOT / name, entries[name][current])
        systemctl("restart", *UNITS)
        raise


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    entries = load()
    if args.verify:
        print("PAYLOAD_OK", len(entries))
        return
    if args.status:
        states = layout(entries)
        print("HOTFIX_STATE", {frozenset({0}): "BASELINE", frozenset({1}): "APPLIED"}.get(
            frozenset(states.values()), "MIXED"))
        print(systemctl("show", "-p", "Id", "-p", "ActiveState", *UNITS))
        return
    if os.geteuid() != 0:
        raise RuntimeError("ROOT_REQUIRED")
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        states = layout(entries)
        check_units(require_active=not args.rollback)
        if args.preflight or args.apply:
            if len(set(states.values())) != 1:
                raise RuntimeError("MIXED_FILES_RUN_ROLLBACK")
            health()
        if args.preflight:
            print("PREFLIGHT_OK")
        else:
            change(entries, states, int(args.apply))
            print("APPLY_OK" if args.apply else "ROLLBACK_OK")


if __name__ == "__main__":
    main()
