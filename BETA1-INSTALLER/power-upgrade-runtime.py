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
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request

OWNER = Path("/var/lib/ugv-day30-4e59f5a/payload/owner")
ADAPTER = Path("/opt/ugv-beta1-readonly/current/BETA1-OWNER-READONLY/owner_readonly")
STORE = Path("/opt/.ugv-beta1-upgrade")
BACKUP = STORE / "physical-power"
TRIGGER = Path("/run/ugv-beta1-power-readback")
DEVICE = Path("/dev/ttyACM1")
OWNER_UNIT = "ugv-hmi.service"
ADAPTER_UNIT = "ugv-beta1-readonly-adapter.service"
UNCHANGED = ("ugv-beta1-demo.target", "ugv-beta1-live-readonly.target")
PATHS = (OWNER / "stop_latch_test/diagnostics.py", OWNER / "web_hmi/pixhawk_telemetry.py",
         ADAPTER / "mapper.py", OWNER / "stop_latch_test/power_readback.py")
OLD = ("650568ac9240e53d59260a5fbe29eeee3d1f168c243e50fb2c470b5aef69efba",
       "0ded61e04464205c9809382061e0a917e15b332ecce2b51d49c39311026ff6c8",
       "f17f0ca3e699e113ac73141dace7cc01921dacbd440a667e796a9e815498a3d8", None)
PACKED = "@PAYLOAD@"
DIGEST = "@DIGEST@"


def sha(content):
    return hashlib.sha256(content).hexdigest()


def run(*args):
    subprocess.run(args, check=True)


def show(unit, prop):
    return subprocess.check_output(["systemctl", "show", unit, "-p", prop, "--value"],
                                   text=True).strip()


def get(port, endpoint):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with client.open(f"http://127.0.0.1:{port}/api/{endpoint}", timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"API_NOT_READY {port}/api/{endpoint}: {exc}") from exc


def configured_command(raw):
    command, separator, metadata = raw.partition(" ; start_time=[")
    if not separator or " ; pid=" not in metadata or not command.startswith("{ path="):
        raise RuntimeError("REFUSE_EXECSTART_FORMAT")
    return command


def guard():
    for service in (OWNER_UNIT, ADAPTER_UNIT, *UNCHANGED):
        run("systemctl", "is-active", "--quiet", service)
    if show(OWNER_UNIT, "WorkingDirectory") != str(OWNER):
        raise RuntimeError("REFUSE_OWNER_PATH")
    command = configured_command(show(OWNER_UNIT, "ExecStart"))
    required = ("current-hold-only", "--brake-hold-only", "--externalnav-observe-only")
    forbidden = ("--externalnav-tx", "--web-arm-boot-id", "--first-motion-traction")
    inhibit = Path("/run/ugv-disarm-policy/inhibit")
    if (not all(x in command for x in required) or any(x in command for x in forbidden)
            or inhibit.is_symlink() or not inhibit.is_file()
            or inhibit.stat().st_uid or inhibit.stat().st_mode & 0o222):
        raise RuntimeError("REFUSE_OWNER_PROFILE")
    pid = int(show(OWNER_UNIT, "MainPID"))
    if pid <= 1 or not stat.S_ISCHR(DEVICE.stat().st_mode):
        raise RuntimeError("REFUSE_SERIAL_DEVICE")
    dev = DEVICE.stat().st_rdev
    owners = set()
    for proc in Path("/proc").iterdir():
        if not proc.name.isdecimal():
            continue
        try:
            for fd in (proc / "fd").iterdir():
                try:
                    info = fd.stat()
                    if stat.S_ISCHR(info.st_mode) and info.st_rdev == dev:
                        owners.add(int(proc.name))
                except FileNotFoundError:
                    pass
        except (FileNotFoundError, ProcessLookupError):
            pass
    if owners != {pid}:
        raise RuntimeError(f"REFUSE_SERIAL_OWNERS {sorted(owners)}")
    stop = get(8084, "production-stop")
    telem = get(8082, "telemetry")
    pwm = get(8084, "owner-diagnostics")["brake_pwm"]
    mode, armed = telem["flight_mode"], telem["armed"]
    checks = {
        "OWNER_STOP_NOT_LATCHED": stop.get("stop_latch") is True,
        "OWNER_MOVEMENT_NOT_BLOCKED": stop.get("movement_allowed") is False,
        "PIXHAWK_DISARMED_NOT_FRESH": armed.get("state") == "FRESH" and armed.get("value") == "DISARMED",
        "PIXHAWK_HOLD_NOT_FRESH": mode.get("state") == "FRESH" and mode.get("value", {}).get("custom_mode") == 4,
        "BRAKE_PWM_NOT_FRESH": pwm.get("servo_state") == "FRESH",
        "BRAKE_PWM_NOT_999_999": (pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")) == (999, 999),
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise RuntimeError(" ".join(failed))
    return pid, command


def originals():
    content = []
    for path in PATHS:
        if path.resolve() != path or path.is_symlink():
            raise RuntimeError("REFUSE_SYMLINK")
        content.append(path.read_bytes() if path.exists() else None)
    return content


def hashes(content):
    return tuple(sha(x) if x is not None else None for x in content)


def candidate(payload, old):
    values = (patch_diagnostics(old[0]), *payload)
    for path, data in zip(PATHS, values):
        compile(data, str(path), "exec")
    return values


def replace(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    meta = path.stat() if path.exists() else None
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            if meta:
                os.fchown(file.fileno(), meta.st_uid, meta.st_gid)
            os.fchmod(file.fileno(), stat.S_IMODE(meta.st_mode) if meta else 0o644)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def restart(command):
    TRIGGER.unlink(missing_ok=True)
    run("systemctl", "restart", OWNER_UNIT)
    run("systemctl", "restart", ADAPTER_UNIT)
    deadline = time.monotonic() + 90
    last = None
    while time.monotonic() < deadline:
        try:
            if guard()[1] != command:
                raise RuntimeError("OWNER_COMMAND_CHANGED")
            state = get(8766, "beta1/state")
            checks = {
                "WRONG_TRANSPORT": state["transport"] == "LIVE_READONLY",
                "TELEMETRY_NOT_FRESH": state["fresh"] is True,
                "COMMANDS_NOT_BLOCKED": state["deployment"]["commands_blocked"] is True,
                "PHYSICAL_STOP_NOT_CONFIRMED": state["stop"] is True,
            }
            failed = [name for name, ok in checks.items() if not ok]
            if not failed:
                return
            raise RuntimeError("LIVE_READONLY " + " ".join(failed))
        except (OSError, KeyError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
            reason = f"{type(exc).__name__}: {exc}"
            if reason != last:
                print("WAIT_PROTECTED_RESTART", reason, file=sys.stderr, flush=True)
                last = reason
        time.sleep(1)
    raise RuntimeError(f"PROTECTED_RESTART_FAILED: {last}")


def swap(new, old, command):
    try:
        for path, data in zip(PATHS, new):
            replace(path, data)
        restart(command)
    except BaseException as apply_error:
        for path, data in zip(PATHS, old):
            replace(path, data)
        if hashes(originals()) != hashes(old):
            raise RuntimeError("ROLLBACK_FILE_HASH_MISMATCH") from apply_error
        print("ROLLBACK_FILES_VERIFIED", flush=True)
        try:
            restart(command)
        except Exception as rollback_error:
            raise RuntimeError(f"INITIAL_FAILURE: {apply_error}; "
                               f"ROLLBACK_FILES_VERIFIED_BUT_HEALTH_FAILED: {rollback_error}") from apply_error
        print("ROLLBACK_HEALTH_VERIFIED", flush=True)
        raise


def saved_baseline():
    if BACKUP.is_symlink() or BACKUP.stat().st_uid or BACKUP.stat().st_mode & 0o077:
        raise RuntimeError("REFUSE_BACKUP_DIRECTORY")
    paths = [BACKUP / str(i) for i in range(3)]
    if any(p.is_symlink() or not p.is_file() or p.stat().st_uid for p in paths):
        raise RuntimeError("REFUSE_BACKUP_FILES")
    old = (*(p.read_bytes() for p in paths), None)
    if hashes(old) != OLD:
        raise RuntimeError("REFUSE_BACKUP_HASH")
    return old


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback", "readback"):
        modes.add_argument("--" + mode, action="store_true")
    parser.add_argument("--confirm-independent-traction-isolation", action="store_true")
    args = parser.parse_args()
    blob = base64.b64decode(PACKED, validate=True)
    if sha(blob) != DIGEST:
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    payload = tuple(base64.b64decode(x, validate=True) for x in json.loads(blob))
    for data in payload:
        compile(data, "<payload>", "exec")
    if args.verify:
        print("PAYLOAD_OK", DIGEST)
        return
    if (os.geteuid() or platform.machine() != "aarch64"
            or b"Raspberry Pi 5" not in Path("/proc/device-tree/model").read_bytes()
            or not re.search(r'(?m)^VERSION_ID="?13"?$', Path("/etc/os-release").read_text())
            or STORE.is_symlink() or STORE.stat().st_uid or STORE.stat().st_mode & 0o077):
        raise RuntimeError("REFUSE_TARGET")
    if args.status:
        print(json.dumps(get(8084, "owner-diagnostics").get("power_readback")))
        for path, digest in zip(PATHS, hashes(originals())):
            print(digest, path)
        return
    if args.preflight:
        old = originals()
        if hashes(old) != OLD or shutil.disk_usage(STORE).free < 16 * 1024**2:
            raise RuntimeError("REFUSE_BASE_OR_SPACE")
        if os.path.lexists(BACKUP):
            saved_baseline()
        candidate(payload, old)
        print("PREFLIGHT_OK", guard()[0])
        return
    if not args.confirm_independent_traction_isolation:
        raise RuntimeError("REFUSE_WITHOUT_PHYSICAL_ISOLATION_CONFIRMATION")
    with (STORE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pid, command = guard()
        current = originals()
        if args.apply:
            if hashes(current) != OLD or shutil.disk_usage(STORE).free < 16 * 1024**2:
                raise RuntimeError("REFUSE_BASE_OR_SPACE")
            new = candidate(payload, current)
            if os.path.lexists(BACKUP):
                saved_baseline()
                print("REUSING_VERIFIED_BACKUP", flush=True)
            else:
                BACKUP.mkdir(mode=0o700)
                for i, data in enumerate(current[:3]):
                    (BACKUP / str(i)).write_bytes(data)
                saved_baseline()
            swap(new, current, command)
            print("APPLY_OK")
        else:
            old = saved_baseline()
            if args.rollback and hashes(current) == OLD:
                print("ROLLBACK_ALREADY_VERIFIED: original files and protected Owner state")
                return
            if hashes(current) != hashes(candidate(payload, old)):
                raise RuntimeError("REFUSE_BACKUP_OR_INSTALLED_HASH")
            if args.rollback:
                swap(old, current, command)
                print("ROLLBACK_OK")
            else:
                started = (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[19]
                TRIGGER.unlink(missing_ok=True)
                fd = os.open(TRIGGER, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                with os.fdopen(fd, "w") as file:
                    file.write(f"{pid} {started} {time.monotonic() + 15}\n")
                print("READBACK_ADMITTED", pid)


if __name__ == "__main__":
    main()
