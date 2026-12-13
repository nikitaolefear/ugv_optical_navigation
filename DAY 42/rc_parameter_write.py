"""Admitted exclusive PARAM_SET for the DAY42 RC practical set.

Writes only the operator-admitted names. Confirmation is a later
PARAM_REQUEST_READ. A PARAM_SET echo is discarded. MODE2 is read and must
stay 4. MOT_THR_MAX=2 is refused: Rover 4.7.2 clamps the live value to 5.
Does not ARM, SET_MODE, RELEASE, or STOP RESET.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import select
import signal
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
READBACK_DIR = HERE if (HERE / "exclusive_readback.py").is_file() else HERE.parent / "DAY 39" / "readback"
if str(READBACK_DIR) not in sys.path:
    sys.path.insert(0, str(READBACK_DIR))

import exclusive_readback as exclusive  # noqa: E402

ROLLBACK = {
    "MODE1": 0.0,
    "MODE6": 10.0,
    "INITIAL_MODE": 0.0,
    "FS_ACTION": 0.0,
    "MOT_THR_MIN": 6.0,
    "MOT_THR_MAX": 100.0,
}
HOLD_ONLY_MODE2 = 4.0
READ_SECONDS = 180
PER_PARAM_SECONDS = 3
ALLOWED_MODES = {0, 4}


def wait_message(mavlink, fd, deadline, expected, *, allow_hold):
    parser = mavlink.MAVLink(None)
    parser.robust_parsing = True
    allowed = ALLOWED_MODES if allow_hold else {0}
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
                if message.base_mode & mavlink.MAV_MODE_FLAG_SAFETY_ARMED:
                    raise RuntimeError("FC heartbeat is ARMED")
                if message.custom_mode not in allowed:
                    raise RuntimeError("FC heartbeat mode is outside MANUAL/HOLD")
                if expected is None:
                    return None
            if expected is not None and message.get_type() == "PARAM_VALUE":
                name = message.param_id
                if isinstance(name, bytes):
                    name = name.decode("ascii", errors="replace")
                if name.rstrip("\0") == expected and math.isfinite(message.param_value):
                    return float(message.param_value)
    raise TimeoutError(f"No fresh 1/1 response for {expected or 'HEARTBEAT'}")


def send_set(mavlink, fd, name, value, deadline):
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
    mavlink.MAVLink(output, srcSystem=255, srcComponent=192).param_set_send(
        1, 1, name.encode("ascii"), float(value), 9)


def drain_echo(mavlink, fd, name, deadline, *, allow_hold):
    discarded = None
    drain_until = min(deadline, time.monotonic() + 1.0)
    while time.monotonic() < drain_until:
        try:
            discarded = wait_message(
                mavlink, fd, min(drain_until, time.monotonic() + 0.2), name,
                allow_hold=allow_hold)
        except TimeoutError:
            if discarded is not None:
                break
    if discarded is None:
        raise RuntimeError("PARAM_SET echo was not observed; confirmation is ambiguous")
    return discarded


def read_param(mavlink, fd, name, deadline, *, allow_hold):
    import termios

    termios.tcflush(fd, termios.TCIFLUSH)
    exclusive.send_request(mavlink, fd, name, deadline)
    return wait_message(
        mavlink, fd, min(deadline, time.monotonic() + PER_PARAM_SECONDS), name,
        allow_hold=allow_hold)


def confirm_param(mavlink, fd, name, expected, deadline, *, allow_hold):
    first = read_param(mavlink, fd, name, deadline, allow_hold=allow_hold)
    second = read_param(mavlink, fd, name, deadline, allow_hold=allow_hold)
    if first != expected or second != expected or first != second:
        raise RuntimeError(f"Readback mismatch for {name}: {first}, {second}, expected {expected}")
    print(json.dumps({"source": "1/1", "parameter": name, "value": first, "confirmed": True}), flush=True)
    return first


def write_one(mavlink, fd, name, value, deadline, *, allow_hold):
    import termios

    termios.tcflush(fd, termios.TCIFLUSH)
    send_set(mavlink, fd, name, value, deadline)
    echo = drain_echo(mavlink, fd, name, deadline, allow_hold=allow_hold)
    print(json.dumps({"param_set_echo_discarded": name, "echo": echo}), flush=True)
    termios.tcflush(fd, termios.TCIFLUSH)
    return confirm_param(mavlink, fd, name, float(value), deadline, allow_hold=allow_hold)


def exclusive_write(mavlink, identity, targets):
    import termios

    with exclusive.exclusive_port(identity) as fd:
        termios.tcflush(fd, termios.TCIFLUSH)
        deadline = time.monotonic() + READ_SECONDS
        wait_message(mavlink, fd, min(deadline, time.monotonic() + 4), None, allow_hold=False)
        before = {}
        for name in list(ROLLBACK) + ["MODE2"]:
            if exclusive.ownership([os.getpid()]) != identity or exclusive.unit()[2] != 0:
                raise RuntimeError("Exclusive window lost")
            before[name] = read_param(mavlink, fd, name, deadline, allow_hold=False)
            print(json.dumps({"source": "1/1", "parameter": name, "value": before[name], "phase": "before"}), flush=True)
        if before["MODE2"] != HOLD_ONLY_MODE2:
            raise RuntimeError("MODE2 is not Hold; write refused")
        for name, initial in ROLLBACK.items():
            if before[name] != initial:
                raise RuntimeError(f"Live {name}={before[name]} differs from rollback {initial}")
        after = dict(before)
        allow_hold = False
        for name, value in targets:
            if exclusive.ownership([os.getpid()]) != identity or exclusive.unit()[2] != 0:
                raise RuntimeError("Exclusive window lost")
            after[name] = write_one(
                mavlink, fd, name, value, deadline, allow_hold=allow_hold or name == "MODE1")
            if name == "MODE1":
                allow_hold = True
        after["MODE2"] = read_param(mavlink, fd, "MODE2", deadline, allow_hold=True)
        if after["MODE2"] != HOLD_ONLY_MODE2:
            raise RuntimeError("MODE2 changed")
        print(json.dumps({"rc_parameter_write": {"before": before, "after": after}}), flush=True)
        return after


def transaction(recorder, mavlink, targets):
    exclusive.trusted_socket_helper()
    exclusive.socket_identity(exclusive.SOCKET)
    before = exclusive.prove_active()
    first = exclusive.guarded_sample(recorder)
    if first["owner_pid"] != before[0]:
        raise RuntimeError("Owner changed before stop")
    success = False
    values = None
    restored = None
    try:
        exclusive.run("systemctl", "stop", exclusive.UNIT, seconds=35)
        values = exclusive_write(mavlink, before[2], targets)
        success = True
    finally:
        for name in exclusive.SIGNALS:
            signal.signal(getattr(signal, name, signal.SIGTERM), signal.SIG_IGN)
        restored = exclusive.restore(recorder)
        if restored[2:] != before[2:]:
            raise RuntimeError("Restored serial identity or Owner profile changed")
        print("OWNER_RESTORED", restored[0], flush=True)
        exclusive.observe_60(recorder, restored, first, modes=(0, 4))
        print("POST_RESTORE_60S_PASS", flush=True)
    if success:
        print("WRITE_PASS", flush=True)
        print(json.dumps({"rc_parameter_write_result": values}), flush=True)


def parse_targets(mot_thr_max):
    if mot_thr_max == 2:
        raise RuntimeError("MOT_THR_MAX=2 is outside Rover 4.7.2 range 5..100")
    if mot_thr_max not in (5, None):
        raise RuntimeError("This window writes MOT_THR_MAX only as 5, or skips it")
    targets = [
        ("MOT_THR_MIN", 0.0),
        ("MODE1", 4.0),
        ("MODE6", 4.0),
        ("INITIAL_MODE", 4.0),
        ("FS_ACTION", 2.0),
    ]
    if mot_thr_max == 5:
        targets.insert(1, ("MOT_THR_MAX", 5.0))
    return targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("write", "restore-only"))
    parser.add_argument("--param-set-admitted", action="store_true")
    parser.add_argument("--owner-down-admitted", action="store_true")
    parser.add_argument("--traction-isolated", action="store_true")
    parser.add_argument("--platform-fixed", action="store_true")
    parser.add_argument("--independent-stop-reachable", action="store_true")
    parser.add_argument("--brakes-physically-clamped", action="store_true")
    parser.add_argument("--operator-present", action="store_true")
    parser.add_argument("--mot-thr-max", type=int, choices=(5,))
    parser.add_argument("--skip-mot-thr-max", action="store_true")
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Operator sudo is required")
    if args.action == "write":
        missing = [name for name, flag in (
            ("param_set_admitted", args.param_set_admitted),
            ("owner_down_admitted", args.owner_down_admitted),
            ("traction_isolated", args.traction_isolated),
            ("platform_fixed", args.platform_fixed),
            ("independent_stop_reachable", args.independent_stop_reachable),
            ("brakes_physically_clamped", args.brakes_physically_clamped),
            ("operator_present", args.operator_present),
        ) if not flag]
        if missing:
            parser.error("Operator admission incomplete: " + ",".join(missing))
        if bool(args.mot_thr_max) == bool(args.skip_mot_thr_max):
            parser.error("Choose either --mot-thr-max 5 or --skip-mot-thr-max")
        targets = parse_targets(None if args.skip_mot_thr_max else args.mot_thr_max)
    recorder_path = HERE / "record_hold_stability.py"
    if not recorder_path.is_file():
        recorder_path = HERE.parent / "DAY 31" / "integration" / "record_hold_stability.py"
    recorder, _ = exclusive.load_recorder(recorder_path)
    with exclusive.session_lock():
        if args.action == "write":
            from pymavlink.dialects.v20 import ardupilotmega
            transaction(recorder, ardupilotmega, targets)
        else:
            restored = exclusive.restore(recorder)
            exclusive.observe_60(recorder, restored, modes=(0, 4))
            print("POST_RESTORE_60S_PASS", flush=True)


if __name__ == "__main__":
    main()
