#!/usr/bin/env python3
"""OPTIONAL — set RC_OPTIONS |= 4 (ignore receiver failsafe bit) after operator approval.

Usage (explicit):
  sudo -n python -I 12_set_rc_options_bit2.py apply   # 34 -> 38 expected
  sudo -n python -I 12_set_rc_options_bit2.py revert  # 38 -> 34 if we set it

Does not ARM/RELEASE/traction. Stops Owner for exclusive serial, restores HOLD-only.
Refuses if current RC_OPTIONS is not the expected baseline/target.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from pymavlink import mavutil

UNIT = "ugv-hmi.service"
PORT = "/dev/ttyACM1"
SOCK = Path("/run/ugv-pixhawk-control/backend.sock")
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
BASELINE = 34
TARGET = 38  # baseline | 4
RECORD = Path("/var/lib/ugv-day30-4e59f5a/web-direct-cycle/rc-options-bit2.json")


def run(*args):
    return subprocess.run(args, check=True, text=True)


def sole_serial_owner(pid=None):
    owners = set()
    for process in Path("/proc").iterdir():
        if not process.name.isdecimal():
            continue
        try:
            for fd in (process / "fd").iterdir():
                if fd.is_symlink() and os.readlink(fd) == PORT:
                    owners.add(int(process.name))
        except (FileNotFoundError, ProcessLookupError):
            continue
    return owners == ({pid} if pid else set())


def clear_sock():
    if SOCK.exists():
        SOCK.unlink()


def from_fc(message):
    return (message.get_srcSystem(), message.get_srcComponent()) == (1, 1)


def wait_for(connection, kind, predicate, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        message = connection.recv_match(type=kind, blocking=True, timeout=0.25)
        if message is not None and from_fc(message) and predicate(message):
            return message
    raise RuntimeError(f"No qualifying {kind}")


def get_param(connection, name):
    for _ in range(4):
        connection.mav.param_request_read_send(1, 1, name.encode("ascii"), -1)
        try:
            return wait_for(
                connection, "PARAM_VALUE", lambda row: row.param_id == name, seconds=2
            ).param_value
        except RuntimeError:
            pass
    raise RuntimeError(f"No PARAM_VALUE for {name}")


def set_param(connection, name, value):
    mav = mavutil.mavlink
    connection.mav.param_set_send(1, 1, name.encode("ascii"), float(value), mav.MAV_PARAM_TYPE_REAL32)
    response = wait_for(connection, "PARAM_VALUE", lambda row: row.param_id == name)
    if response.param_value != float(value):
        raise RuntimeError(f"SET failed {name}: got {response.param_value}")
    if get_param(connection, name) != float(value):
        raise RuntimeError(f"Readback failed {name}")


def with_serial(fn):
    if not INHIBIT.is_file():
        raise SystemExit("inhibit required")
    run("systemctl", "stop", UNIT)
    try:
        if not sole_serial_owner():
            raise RuntimeError("serial still owned")
        clear_sock()
        connection = mavutil.mavlink_connection(
            PORT, baud=115200, source_system=255, source_component=192, autoreconnect=False
        )
        try:
            wait_for(connection, "HEARTBEAT", lambda row: row.autopilot == 3 and row.type == 10)
            return fn(connection)
        finally:
            connection.close()
    finally:
        clear_sock()
        run("systemctl", "start", UNIT)
        for _ in range(40):
            if subprocess.check_output(["systemctl", "is-active", UNIT], text=True).strip() == "active":
                break
            time.sleep(0.2)


def apply_bit2(connection):
    current = int(get_param(connection, "RC_OPTIONS"))
    if current != BASELINE:
        raise RuntimeError(f"Refuse apply: RC_OPTIONS={current}, expected baseline {BASELINE}")
    set_param(connection, "RC_OPTIONS", TARGET)
    RECORD.parent.mkdir(parents=True, exist_ok=True)
    RECORD.write_text(json.dumps({"from": BASELINE, "to": TARGET, "at": time.time()}) + "\n")
    print(f"RC_OPTIONS {BASELINE} -> {TARGET}", flush=True)


def revert_bit2(connection):
    current = int(get_param(connection, "RC_OPTIONS"))
    if current != TARGET:
        raise RuntimeError(f"Refuse revert: RC_OPTIONS={current}, expected {TARGET}")
    set_param(connection, "RC_OPTIONS", BASELINE)
    if RECORD.exists():
        RECORD.unlink()
    print(f"RC_OPTIONS {TARGET} -> {BASELINE}", flush=True)


def main():
    if sys.argv[1:] == ["apply"]:
        with_serial(apply_bit2)
    elif sys.argv[1:] == ["revert"]:
        with_serial(revert_bit2)
    else:
        raise SystemExit("Expected: apply | revert  (operator-approved only)")


if __name__ == "__main__":
    main()
