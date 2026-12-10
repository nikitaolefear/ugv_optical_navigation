"""Exclusive, two-parameter readback and restore for the admitted HOLD-only Owner."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import select
import signal
import stat
import subprocess
import time

from hold_observer import get_stop, load_recorder, release_contract

UNIT = "ugv-hmi.service"
HELPER = "/usr/local/libexec/ugv-pixhawk-owners"
SOCKET = Path("/run/ugv-pixhawk-control/backend.sock")
CLEAR = Path(__file__).with_name("clear-backend-sock")
CLEAR_SHA256 = "eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03"
PORT = "/dev/serial/by-id/usb-Holybro_Pixhawk6C_260025000C51333336373039-if02"
PARAMS = {"UGVB_APPLY_ONLY": 1, "UGVB_SERVICE": 0}
SIGNALS = ("SIGHUP", "SIGINT", "SIGTERM")
READ_SECONDS = 12


class Interrupted(RuntimeError):
    pass


def run(*args, seconds=8):
    return subprocess.check_output(args, text=True, timeout=seconds).strip()


def unit():
    result = dict(line.split("=", 1) for line in run(
        "systemctl", "show", UNIT, "-p", "MainPID", "-p", "NRestarts", "-p", "ActiveState",
        "-p", "SubState").splitlines())
    return result["ActiveState"], result["SubState"], int(result["MainPID"]), int(result["NRestarts"])


def ownership(expected):
    data = json.loads(run(HELPER))
    if data.get("complete") is not True or data.get("owners") != expected or data.get("port") != PORT:
        raise RuntimeError("Serial owner/identity check failed")
    identity = data["identity"]
    return identity["dev"], identity["ino"], identity["rdev"]


def guarded_sample(recorder, anchor=None, *, modes=(0,)):
    row = recorder.sample_pi(anchor)
    if (row["errors"] or not row["journal_covered"] or row["usb_events"] != []
        or row["mode"] not in modes or row["disarmed"] is not True
        or not recorder.fresh(row["heartbeat_age_s"]) or row["heartbeat_reason"] is not None
        or row["inhibit"] is not True or row["pwm_fresh"] is not True or row["servo_pwm"] != [999, 999]
        or row["tx_enabled"] is not False or row["sent"] != 0
        or row["undervoltage_flags"] is None or row["undervoltage_flags"] & 1
        or not row["fc_uptime_sources"] or not release_contract(get_stop(recorder))):
        raise RuntimeError("Owner snapshot failed expected mode, DISARMED, protections, USB or freshness checks")
    return row


def current_profile(pid):
    args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    if not {b"--externalnav-observe-only", b"--brake-hold-only",
            b"--functional-brake-boot-id"} <= set(args):
        raise RuntimeError("Expected the current HOLD-only/observe-only Owner profile")
    boot_index = args.index(b"--functional-brake-boot-id") + 1
    if args[boot_index] != Path("/proc/sys/kernel/random/boot_id").read_bytes().strip():
        raise RuntimeError("Owner profile belongs to a different boot")
    return args


def prove_active():
    active, substate, pid, restarts = unit()
    if (active, substate) != ("active", "running") or pid <= 0:
        raise RuntimeError("Owner is not active/running")
    identity = ownership([pid])
    return pid, restarts, identity, current_profile(pid)


def send_request(mavlink, fd, param, deadline):
    def write(frame):
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([], [fd], [], remaining)[1]:
            raise TimeoutError("Serial write deadline")
        if os.write(fd, frame) != len(frame):
            raise OSError("Short MAVLink write")
        return len(frame)

    class Output:
        pass
    output = Output()
    output.write = write
    mavlink.MAVLink(output, srcSystem=255, srcComponent=192).param_request_read_send(
        1, 1, param.encode("ascii"), -1)


def wait_message(mavlink, fd, deadline, expected):
    parser = mavlink.MAVLink(None)
    parser.robust_parsing = True
    while (remaining := deadline - time.monotonic()) > 0:
        if not select.select([fd], [], [], remaining)[0]:
            break
        data = os.read(fd, 4096)
        if not data:
            raise OSError("Serial EOF")
        for message in parser.parse_buffer(data) or ():
            if (message.get_srcSystem(), message.get_srcComponent()) != (1, 1):
                continue
            if message.get_type() == "HEARTBEAT":
                if message.base_mode & mavlink.MAV_MODE_FLAG_SAFETY_ARMED or message.custom_mode != 0:
                    raise RuntimeError("FC heartbeat is no longer MANUAL/DISARMED")
                if expected is None:
                    return None
            if expected is not None and message.get_type() == "PARAM_VALUE":
                name = message.param_id
                if isinstance(name, bytes):
                    name = name.decode("ascii", errors="replace")
                if name.rstrip("\0") == expected and math.isfinite(message.param_value):
                    return message.param_value
    raise TimeoutError(f"No fresh 1/1 response for {expected or 'HEARTBEAT'}")


@contextmanager
def exclusive_port(identity):
    import fcntl
    import termios
    import tty

    if unit()[2] != 0 or ownership([]) != identity:
        raise RuntimeError("Port did not become unowned after Owner stopped")
    fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
    original = None
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.ioctl(fd, termios.TIOCEXCL)
        info = os.fstat(fd)
        if (not stat.S_ISCHR(info.st_mode) or (info.st_dev, info.st_ino, info.st_rdev) != identity
            or ownership([os.getpid()]) != identity or unit()[2] != 0):
            raise RuntimeError("Port changed or is not exclusive")
        original = termios.tcgetattr(fd)
        tty.setraw(fd, termios.TCSANOW)
        settings = termios.tcgetattr(fd)
        settings[2] |= termios.CLOCAL | termios.CREAD
        settings[4] = settings[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, settings)
        yield fd
    finally:
        try:
            if original is not None:
                termios.tcsetattr(fd, termios.TCSANOW, original)
        finally:
            os.close(fd)


def exclusive_read(mavlink, identity):
    import termios

    with exclusive_port(identity) as fd:
        termios.tcflush(fd, termios.TCIFLUSH)
        deadline = time.monotonic() + READ_SECONDS
        wait_message(mavlink, fd, min(deadline, time.monotonic() + 4), None)
        result = {}
        for name in PARAMS:
            if ownership([os.getpid()]) != identity or unit()[2] != 0:
                raise RuntimeError("Exclusive window lost")
            termios.tcflush(fd, termios.TCIFLUSH)
            send_request(mavlink, fd, name, deadline)
            result[name] = wait_message(mavlink, fd, min(deadline, time.monotonic() + 3), name)
            print(json.dumps({"source": "1/1", "parameter": name, "value": result[name]}), flush=True)
        if ownership([os.getpid()]) != identity:
            raise RuntimeError("Exclusive window lost")
        if result != PARAMS:
            raise RuntimeError("Parameter mismatch")
        return result


def trusted_socket_helper():
    directory = CLEAR.parent.lstat()
    info = CLEAR.lstat()
    if (not stat.S_ISDIR(directory.st_mode) or directory.st_uid != 0
        or directory.st_mode & 0o077 or not stat.S_ISREG(info.st_mode)
        or info.st_uid != 0 or info.st_mode & 0o022
        or hashlib.sha256(CLEAR.read_bytes()).hexdigest() != CLEAR_SHA256):
        raise RuntimeError("Staged stale socket helper failed trust checks")
    return CLEAR


def socket_identity(path):
    import grp
    import pwd

    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    uid = pwd.getpwnam("ugvs2").pw_uid
    gid = grp.getgrnam("ugv-rpc-owner").gr_gid
    if not stat.S_ISSOCK(info.st_mode) or (info.st_uid, info.st_gid) != (uid, gid):
        raise RuntimeError("Backend socket has unexpected type or owner")
    return info.st_dev, info.st_ino


def clear_stale_socket():
    helper = trusted_socket_helper()
    initial = socket_identity(SOCKET)
    if initial is None:
        return
    active, _, pid, _ = unit()
    if active not in {"inactive", "failed"} or pid != 0:
        raise RuntimeError("Refusing socket cleanup while Owner can be active")
    ownership([])
    if socket_identity(SOCKET) != initial:
        raise RuntimeError("Backend socket changed during recovery checks")
    # The approved helper refuses a real listener or any outcome except ECONNREFUSED.
    run("/bin/bash", str(helper))
    if socket_identity(SOCKET) is not None:
        raise RuntimeError("Backend socket still exists after stale cleanup")


def restore(recorder):
    if not recorder.inhibit_trusted():
        raise RuntimeError("Trusted inhibit lost: operator intervention required")
    state, _, pid, _ = unit()
    if state == "active" and pid:
        return prove_active()
    # Explicit stop/start jobs can outlive an interrupted systemctl subprocess.
    if state not in {"inactive", "failed"} or pid:
        run("systemctl", "stop", UNIT, seconds=35)
    if unit()[2] != 0:
        raise RuntimeError("Owner did not stop cleanly")
    ownership([])
    clear_stale_socket()
    run("systemctl", "start", UNIT, seconds=35)
    deadline = time.monotonic() + 8
    while True:
        try:
            return prove_active()
        except (ValueError, RuntimeError, OSError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.5)


def observe_60(recorder, restored, first=None, *, modes=(0,)):
    pid, restarts, _, _ = restored
    started = None
    last = time.monotonic()
    anchor = first
    while True:
        row = guarded_sample(recorder, anchor["journal_cursor"] if anchor else None, modes=modes)
        now = time.monotonic()
        if (row["owner_pid"] != pid or prove_active() != restored or now - last > 10
            or anchor and (row["pi_boot_id"] != anchor["pi_boot_id"] or recorder.fc_reboot(row, anchor) is not False)):
            raise RuntimeError("Post-restore continuity failure")
        if started is None:
            started = now
        print(json.dumps({"post_restore_elapsed_s": round(now - started, 3), **row}), flush=True)
        if now - started >= 60:
            return
        anchor, last = row, now
        time.sleep(1)


def interrupted(signum, _frame):
    raise Interrupted(f"Signal {signum}")


def transaction(recorder, mavlink):
    trusted_socket_helper()
    socket_identity(SOCKET)
    before = prove_active()
    first = guarded_sample(recorder)
    if first["owner_pid"] != before[0]:
        raise RuntimeError("Owner changed before stop")
    success = False
    try:
        run("systemctl", "stop", UNIT, seconds=35)
        exclusive_read(mavlink, before[2])
        success = True
    finally:
        for name in SIGNALS:
            signal.signal(getattr(signal, name, signal.SIGTERM), signal.SIG_IGN)
        restored = restore(recorder)
        if restored[2:] != before[2:]:
            raise RuntimeError("Restored serial identity or Owner profile changed")
        print("OWNER_RESTORED", restored[0], flush=True)
        observe_60(recorder, restored, first)
        print("POST_RESTORE_60S_PASS", flush=True)
    if success:
        print("READBACK_PASS", flush=True)


@contextmanager
def session_lock():
    import fcntl

    for name in SIGNALS:
        signal.signal(getattr(signal, name, signal.SIGTERM), interrupted)
    with os.fdopen(os.open("/run/lock/ugv-exclusive-readback.lock",
                          os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("readback", "restore-only", "check-only"))
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Operator sudo is required")
    recorder, _ = load_recorder(Path(__file__).with_name("record_hold_stability.py"))
    with session_lock():
        if args.action == "readback":
            from pymavlink.dialects.v20 import ardupilotmega
            transaction(recorder, ardupilotmega)
        else:
            restored = restore(recorder) if args.action == "restore-only" else prove_active()
            observe_60(recorder, restored)
            print("POST_RESTORE_60S_PASS", flush=True)


if __name__ == "__main__":
    main()
