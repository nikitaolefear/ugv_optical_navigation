"""Restart Pixhawk Lua scripting after a confirmed profile parameter window.

Rover 4.7.2 accepts MAV_CMD_SCRIPTING 42701 with param1 3. That command stops
every Lua script and starts the scripting engine again. It does not reboot the
FC and it does not write SCR_ENABLE. A confirmed parameter pair is not proof
that the new Lua branch is running.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import time

import web_manual_profile_transition as profile

MAV_CMD_SCRIPTING = 42701
SCRIPTING_RESTART = 3
MAV_RESULT_ACCEPTED = 0
RESTART_SECONDS = 15
APPLY_PWM = 999
ADMISSION = (
    "lua_restart_admitted",
    "owner_down_admitted",
    "traction_isolated",
    "platform_fixed",
    "independent_stop_reachable",
    "brakes_physically_clamped",
)
READY_PHASE = {
    "web-manual": "parameters_confirmed",
    "hold-only": "hold_only_confirmed",
}


def require_admission(flags):
    missing = [name for name in ADMISSION if flags.get(name) is not True]
    if missing:
        raise RuntimeError("Operator admission incomplete: " + ",".join(missing))


def rover_472(flight_sw_version):
    if not isinstance(flight_sw_version, int):
        return False
    major = (flight_sw_version >> 24) & 0xFF
    minor = (flight_sw_version >> 16) & 0xFF
    patch = (flight_sw_version >> 8) & 0xFF
    return (major, minor, patch) == (4, 7, 2)


def release_permitted():
    return False


def traction_permitted():
    return False


def brake_outputs_ready(pwm):
    return pwm == [APPLY_PWM, APPLY_PWM]


def profile_branch(profile_name, hold_rx):
    if profile_name == "hold-only":
        return hold_rx == "APPLY_ONLY"
    if profile_name == "web-manual":
        return hold_rx is None
    return False


def restart(port, journal, flags, profile_name):
    require_admission(flags)
    if release_permitted() or traction_permitted():
        raise RuntimeError("Traction or RELEASE permission is closed")
    row = journal.load()
    if not row or row.get("phase") != READY_PHASE.get(profile_name):
        raise RuntimeError("Lua restart requires a confirmed parameter window")
    evidence = port.read_restart_evidence(profile_name)
    if evidence.get("firmware_472") is not True:
        raise RuntimeError("Firmware is not confirmed Rover 4.7.2")
    if evidence.get("scr_enable") != 1:
        raise RuntimeError("SCR_ENABLE is not 1")
    if evidence.get("lua_matches") is not True or evidence.get("scripts_present") is not True:
        raise RuntimeError("Required Lua script is missing or does not match")
    if not brake_outputs_ready(evidence.get("pwm")):
        raise RuntimeError("Brake outputs are not confirmed at APPLY")
    if evidence.get("profile_matches") is not True:
        raise RuntimeError("Active profile parameters are not confirmed")
    before_boot_ms = None
    reader = getattr(port, "read_boot_time_ms", None)
    if callable(reader):
        try:
            before_boot_ms = reader()
        except TimeoutError:
            before_boot_ms = None
    if not isinstance(before_boot_ms, int) or before_boot_ms < 0:
        before_boot_ms = None
    journal.save(dict(row, phase="lua_restart_intent", profile=profile_name,
                      restart_before_boot_ms=before_boot_ms))
    try:
        result = port.restart_scripting()
        if result.get("ack") != MAV_RESULT_ACCEPTED:
            raise RuntimeError("Scripting restart was not accepted")
        if result.get("stopped") is not True or result.get("restarted") is not True:
            raise RuntimeError("Scripting restart was not confirmed")
        if result.get("lua_error"):
            raise RuntimeError("Lua error after restart: " + result["lua_error"])
        after = port.read_restart_evidence(profile_name)
        if after.get("lua_matches") is not True or after.get("scripts_present") is not True:
            raise RuntimeError("Required Lua script is missing after restart")
        if after.get("profile_matches") is not True:
            raise RuntimeError("Active profile parameters changed across restart")
        if not brake_outputs_ready(after.get("pwm")):
            raise RuntimeError("Brake outputs are not confirmed at APPLY after restart")
    except Exception:
        current = journal.load() or row
        journal.save(dict(current, phase="lua_restart_incomplete", profile=profile_name))
        raise
    journal.save(dict(row, phase="lua_restart_confirmed", profile=profile_name,
                      restart_before_boot_ms=before_boot_ms))
    return {
        "phase": "lua_restart_confirmed",
        "profile": profile_name,
        "lua_restart": True,
        "active_profile_confirmed": False,
        "release_permitted": False,
    }


def confirm_active_profile(profile_name, evidence):
    if evidence.get("restart_confirmed") is not True:
        return False
    if evidence.get("lua_matches") is not True or evidence.get("scripts_present") is not True:
        return False
    if evidence.get("profile_matches") is not True:
        return False
    if not brake_outputs_ready(evidence.get("pwm")):
        return False
    if evidence.get("lua_error"):
        return False
    if profile_name == "web-manual" and evidence.get("prior_apply_only_receipt") is not True:
        return False
    return profile_branch(profile_name, evidence.get("hold_rx"))


class LivePort:
    def __init__(self, readback, link, base, recorder):
        self.readback = readback
        self.link = link
        self.base = base
        self.recorder = recorder
        self.inner = profile.LivePort(readback, link)

    def read_restart_evidence(self, profile_name):
        evidence = self.inner.read_evidence()
        version = self._autopilot_version()
        scr_enable = self.link.parameter("SCR_ENABLE")
        pwm = self._servo_pwm()
        errors = profile.profile_errors(self.readback, evidence["parameters"], profile_name)
        return {
            "firmware_472": rover_472(version),
            "scr_enable": scr_enable,
            "lua_matches": evidence["lua_matches"],
            "scripts_present": evidence["lua_matches"],
            "pwm": pwm,
            "profile_matches": not errors,
        }

    def read_boot_time_ms(self):
        self.link.guard()
        self.link.operation_deadline = min(self.link.deadline, time.monotonic() + 3)

        def match(message):
            if message.get_type() == "SYSTEM_TIME":
                return int(message.time_boot_ms)
            return None

        return self.link.receive(match)

    def _autopilot_version(self):
        self.link.guard()
        self.link.operation_deadline = min(self.link.deadline, time.monotonic() + 3)
        self.link.sender.autopilot_version_request_send(1, 1)

        def match(message):
            if message.get_type() == "AUTOPILOT_VERSION":
                return int(message.flight_sw_version)
            return None

        return self.link.receive(match)

    def _servo_pwm(self):
        self.link.guard()
        self.link.operation_deadline = min(self.link.deadline, time.monotonic() + 3)

        def match(message):
            if message.get_type() == "SERVO_OUTPUT_RAW" and message.port == 0:
                return [int(message.servo5_raw), int(message.servo6_raw)]
            return None

        return self.link.receive(match)

    def restart_scripting(self):
        self.link.guard()
        self.link.operation_deadline = min(self.link.deadline, time.monotonic() + RESTART_SECONDS)
        self.link.sender.command_long_send(1, 1, MAV_CMD_SCRIPTING, 0, SCRIPTING_RESTART, 0, 0, 0, 0, 0, 0)
        seen = {"ack": None, "stopped": False, "restarted": False, "lua_error": None}

        def match(message):
            kind = message.get_type()
            if kind == "COMMAND_ACK" and message.command == MAV_CMD_SCRIPTING:
                seen["ack"] = int(message.result)
            elif kind == "STATUSTEXT":
                text = message.text
                if isinstance(text, bytes):
                    text = text.decode("ascii", errors="replace")
                text = text.rstrip("\0")
                if text == "Scripting: stopped":
                    seen["stopped"] = True
                elif text == "Scripting: restarted":
                    seen["restarted"] = True
                elif text.startswith("Lua:"):
                    seen["lua_error"] = text
            if seen["ack"] is not None and seen["stopped"] and seen["restarted"]:
                return dict(seen)
            return None

        return self.link.receive(match)

def run_live(profile_name, flags):
    readback = profile.readback_module()
    base = readback.load_base()
    recorder, _ = base.load_recorder(readback.recorder_path())
    from pymavlink.dialects.v20 import ardupilotmega
    import termios

    journal = profile.Journal(profile.JOURNAL)
    with base.session_lock():
        base.trusted_socket_helper()
        base.socket_identity(base.SOCKET)
        before = base.prove_active()
        first = base.guarded_sample(recorder, modes=(readback.HOLD,))
        if first["owner_pid"] != before[0]:
            raise RuntimeError("Owner changed before stop")
        if first.get("servo_pwm") != [APPLY_PWM, APPLY_PWM]:
            raise RuntimeError("Brake outputs are not confirmed at APPLY")
        for name in base.SIGNALS:
            base.signal.signal(getattr(base.signal, name), base.interrupted)
        result = None
        try:
            base.run("systemctl", "stop", base.UNIT, seconds=35)
            with base.exclusive_port(before[2]) as fd:
                termios.tcflush(fd, termios.TCIFLUSH)
                link = readback.Link(ardupilotmega, fd, before[2], base)
                port = LivePort(readback, link, base, recorder)
                result = restart(port, journal, flags, profile_name)
        finally:
            for name in base.SIGNALS:
                base.signal.signal(getattr(base.signal, name), base.signal.SIG_IGN)
            restored = base.restore(recorder)
            if restored[2:] != before[2:]:
                raise RuntimeError("Restored serial identity or Owner profile changed")
            print("OWNER_RESTORED", restored[0], flush=True)
            base.observe_60(recorder, restored, first, modes=(readback.HOLD,))
            print("POST_RESTORE_60S_PASS", flush=True)
        print(json.dumps(result, sort_keys=True), flush=True)
        print("LUA_RESTART_PASS", flush=True)
        print("ACTIVE_PROFILE_UNCONFIRMED", flush=True)
        print("RELEASE_FORBIDDEN", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("profile", choices=("web-manual", "hold-only"))
    parser.add_argument("--lua-restart-admitted", action="store_true")
    parser.add_argument("--owner-down-admitted", action="store_true")
    parser.add_argument("--traction-isolated", action="store_true")
    parser.add_argument("--platform-fixed", action="store_true")
    parser.add_argument("--independent-stop-reachable", action="store_true")
    parser.add_argument("--brakes-physically-clamped", action="store_true")
    args = parser.parse_args()
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        parser.error("Separate operator sudo is required")
    flags = {name: getattr(args, name) for name in ADMISSION}
    try:
        require_admission(flags)
        run_live(args.profile, flags)
    except (RuntimeError, OSError, TimeoutError) as exc:
        parser.exit(1, f"Lua restart: {exc}\n")


if __name__ == "__main__":
    main()
