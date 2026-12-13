"""Read-only RC/mode/failsafe/motor parameter window.

Reuses the accepted exclusive serial, Owner stop, socket guard and restore.
Sends only PARAM_REQUEST_READ. Does not PARAM_SET, SET_MODE, ARM, RELEASE,
or STOP RESET. Current DAY42 FC mode after ELRS is MANUAL/DISARMED.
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

PARAMS = (
    "RCMAP_ROLL", "RCMAP_PITCH", "RCMAP_THROTTLE", "RCMAP_YAW",
    "RC1_MIN", "RC1_MAX", "RC1_TRIM", "RC1_DZ", "RC1_REVERSED", "RC1_OPTION",
    "RC2_MIN", "RC2_MAX", "RC2_TRIM", "RC2_DZ", "RC2_REVERSED", "RC2_OPTION",
    "RC3_MIN", "RC3_MAX", "RC3_TRIM", "RC3_DZ", "RC3_REVERSED", "RC3_OPTION",
    "RC4_MIN", "RC4_MAX", "RC4_TRIM", "RC4_DZ", "RC4_REVERSED", "RC4_OPTION",
    "RC5_MIN", "RC5_MAX", "RC5_TRIM", "RC5_DZ", "RC5_REVERSED", "RC5_OPTION",
    "RC6_MIN", "RC6_MAX", "RC6_TRIM", "RC6_DZ", "RC6_REVERSED", "RC6_OPTION",
    "RC7_MIN", "RC7_MAX", "RC7_TRIM", "RC7_DZ", "RC7_REVERSED", "RC7_OPTION",
    "RC8_MIN", "RC8_MAX", "RC8_TRIM", "RC8_DZ", "RC8_REVERSED", "RC8_OPTION",
    "MODE_CH", "MODE1", "MODE2", "MODE3", "MODE4", "MODE5", "MODE6",
    "INITIAL_MODE",
    "FS_THR_ENABLE", "FS_THR_VALUE", "FS_TIMEOUT", "FS_ACTION", "FS_OPTIONS",
    "FS_GCS_ENABLE", "FS_GCS_TIMEOUT", "FS_CRASH_CHECK",
    "RC_OPTIONS", "RC_PROTOCOLS", "RC_OVERRIDE_TIME",
    "SERVO1_FUNCTION", "SERVO2_FUNCTION", "SERVO3_FUNCTION", "SERVO4_FUNCTION",
    "SERVO5_FUNCTION", "SERVO6_FUNCTION",
    "SERVO1_MIN", "SERVO1_MAX", "SERVO3_MIN", "SERVO3_MAX",
    "MOT_PWM_TYPE", "MOT_PWM_FREQ", "MOT_THR_MIN", "MOT_THR_MAX",
    "MOT_SLEWRATE", "CRUISE_SPEED", "CRUISE_THROTTLE",
    "UGVB_APPLY_ONLY", "UGVB_SERVICE", "UGVB_CH_APPLY", "UGVB_CH_RELEASE",
)
READ_SECONDS = 180
PER_PARAM_SECONDS = 3


def wait_param(mavlink, fd, deadline, expected):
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
            if message.get_type() == "PARAM_VALUE":
                name = message.param_id
                if isinstance(name, bytes):
                    name = name.decode("ascii", errors="replace")
                if name.rstrip("\0") == expected and math.isfinite(message.param_value):
                    return float(message.param_value)
            if message.get_type() == "RC_CHANNELS":
                print(json.dumps({
                    "rc_channels": {
                        "ch3": getattr(message, "chan3_raw", None),
                        "ch6": getattr(message, "chan6_raw", None),
                        "ch8": getattr(message, "chan8_raw", None),
                        "rssi": getattr(message, "rssi", None),
                        "chancount": getattr(message, "chancount", None),
                    }
                }), flush=True)
    raise TimeoutError(f"No fresh 1/1 response for {expected}")


def exclusive_read(mavlink, identity):
    import termios

    with exclusive.exclusive_port(identity) as fd:
        termios.tcflush(fd, termios.TCIFLUSH)
        deadline = time.monotonic() + READ_SECONDS
        exclusive.wait_message(mavlink, fd, min(deadline, time.monotonic() + 4), None)
        result = {}
        missing = []
        for name in PARAMS:
            if exclusive.ownership([os.getpid()]) != identity or exclusive.unit()[2] != 0:
                raise RuntimeError("Exclusive window lost")
            termios.tcflush(fd, termios.TCIFLUSH)
            exclusive.send_request(mavlink, fd, name, deadline)
            try:
                result[name] = wait_param(
                    mavlink, fd, min(deadline, time.monotonic() + PER_PARAM_SECONDS), name)
            except TimeoutError:
                missing.append(name)
                result[name] = None
            print(json.dumps({"source": "1/1", "parameter": name, "value": result[name]}), flush=True)
        if exclusive.ownership([os.getpid()]) != identity:
            raise RuntimeError("Exclusive window lost")
        print(json.dumps({"read_count": len(PARAMS), "missing": missing, "values": result}), flush=True)
        if missing:
            raise RuntimeError("Parameter read incomplete: " + ",".join(missing))
        return result


def transaction(recorder, mavlink):
    exclusive.trusted_socket_helper()
    exclusive.socket_identity(exclusive.SOCKET)
    before = exclusive.prove_active()
    first = exclusive.guarded_sample(recorder)
    if first["owner_pid"] != before[0]:
        raise RuntimeError("Owner changed before stop")
    success = False
    values = None
    try:
        exclusive.run("systemctl", "stop", exclusive.UNIT, seconds=35)
        values = exclusive_read(mavlink, before[2])
        success = True
    finally:
        for name in exclusive.SIGNALS:
            signal.signal(getattr(signal, name, signal.SIGTERM), signal.SIG_IGN)
        restored = exclusive.restore(recorder)
        if restored[2:] != before[2:]:
            raise RuntimeError("Restored serial identity or Owner profile changed")
        print("OWNER_RESTORED", restored[0], flush=True)
        exclusive.observe_60(recorder, restored, first)
        print("POST_RESTORE_60S_PASS", flush=True)
    if success:
        print("READBACK_PASS", flush=True)
        print(json.dumps({"rc_parameter_readback": values}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("readback", "restore-only"))
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error("Operator sudo is required")
    recorder_path = HERE / "record_hold_stability.py"
    if not recorder_path.is_file():
        recorder_path = HERE.parent / "DAY 31" / "integration" / "record_hold_stability.py"
    recorder, _ = exclusive.load_recorder(recorder_path)
    with exclusive.session_lock():
        if args.action == "readback":
            from pymavlink.dialects.v20 import ardupilotmega
            transaction(recorder, ardupilotmega)
        else:
            restored = exclusive.restore(recorder)
            exclusive.observe_60(recorder, restored)
            print("POST_RESTORE_60S_PASS", flush=True)


if __name__ == "__main__":
    main()
