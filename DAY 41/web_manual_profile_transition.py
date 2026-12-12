"""Controlled HOLD-only and WEB MANUAL profile transition.

The two writable parameters are UGVB_SERVICE and UGVB_APPLY_ONLY. Each write is
confirmed by a later PARAM_REQUEST_READ. A PARAM_SET echo is not confirmation.
The tool does not restart Lua, install the WEB MANUAL launcher, release brakes,
arm, change mode, or remove inhibit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
READBACK_PIN = "41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918"
JOURNAL = Path("/var/lib/ugv-day41-profile-transition/intent.json")
HOLD_LEASE_S = 0.40
WRITABLE = ("UGVB_SERVICE", "UGVB_APPLY_ONLY")
FORWARD = (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0))
RETURN = (("UGVB_APPLY_ONLY", 1.0), ("UGVB_SERVICE", 0.0))
OPEN_PHASES = {
    "service_intent", "service_confirmed", "apply_intent", "parameters_confirmed",
    "hold_apply_intent", "hold_apply_confirmed", "hold_service_intent", "incomplete",
}
ADMISSION = (
    "profile_transition_admitted",
    "owner_down_admitted",
    "traction_isolated",
    "platform_fixed",
    "independent_stop_reachable",
    "brakes_physically_clamped",
)


def readback_module():
    digest = hashlib.sha256((HERE / "full_fc_readback.py").read_bytes()).hexdigest()
    if digest != READBACK_PIN:
        raise RuntimeError("Source identity mismatch: full_fc_readback.py")
    sys.path.insert(0, str(HERE))
    import full_fc_readback as readback
    readback.verify_pins()
    return readback


def from_fc(system, component):
    return (system, component) == (1, 1)


def release_permitted(_journal=None):
    return False


def traction_permitted():
    return False


def require_admission(flags):
    missing = [name for name in ADMISSION if flags.get(name) is not True]
    if missing:
        raise RuntimeError("Operator admission incomplete: " + ",".join(missing))


def profile_errors(readback, params, profile):
    if profile == "hold-only":
        return readback.hold_only_errors(params)
    if profile == "web-manual":
        return readback.web_manual_errors(params)
    raise RuntimeError("Unknown profile")


def unchanged_except(before, after, allowed):
    changed = [name for name in before if name not in allowed and before.get(name) != after.get(name)]
    if changed:
        raise RuntimeError("Unexpected parameter change: " + ",".join(changed))


class Journal:
    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        if not self.path.is_file():
            return None
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, row):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        payload = json.dumps(row, sort_keys=True) + "\n"
        with temporary.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)

    def unfinished(self):
        row = self.load()
        return bool(row and row.get("phase") in OPEN_PHASES)


def confirm_write(port, name, value, before):
    port.set_parameter(name, value)
    first = port.read_parameter(name)
    second = port.read_parameter(name)
    if first != value or second != value or first != second:
        raise RuntimeError(f"Readback did not confirm {name}")
    after = port.read_parameters()
    if after.get(name) != value:
        raise RuntimeError(f"Profile readback did not confirm {name}")
    unchanged_except(before, after, {name})
    return after


def restore_hold_only(port, journal, boot_id):
    current = port.read_parameters()
    if current.get("UGVB_APPLY_ONLY") != 1.0:
        journal.save({"phase": "hold_apply_intent", "boot_id": boot_id, "parameters": current})
        current = confirm_write(port, "UGVB_APPLY_ONLY", 1.0, current)
        journal.save({"phase": "hold_apply_confirmed", "boot_id": boot_id, "parameters": current})
    if current.get("UGVB_SERVICE") != 0.0:
        journal.save({"phase": "hold_service_intent", "boot_id": boot_id, "parameters": current})
        current = confirm_write(port, "UGVB_SERVICE", 0.0, current)
    readback = readback_module()
    errors = profile_errors(readback, current, "hold-only")
    if errors:
        raise RuntimeError("HOLD-only recovery readback mismatch: " + ",".join(errors))
    journal.save({"phase": "hold_only_confirmed", "boot_id": boot_id, "parameters": current})
    return current


def transition(port, journal, action, flags, boot_id):
    require_admission(flags)
    if traction_permitted() or release_permitted(journal.load()):
        raise RuntimeError("Traction or RELEASE permission is closed")
    readback = readback_module()
    if action == "to-web-manual":
        if journal.unfinished():
            raise RuntimeError("Unfinished profile transition; recover HOLD-only first")
        evidence = port.read_evidence()
        errors = profile_errors(readback, evidence["parameters"], "hold-only")
        if errors:
            raise RuntimeError("HOLD-only profile mismatch: " + ",".join(errors))
        if evidence.get("lua_matches") is not True:
            raise RuntimeError("Active FC Lua does not match the WEB MANUAL candidate")
        port.wait_hold_lease()
        current = evidence["parameters"]
        for phase_intent, phase_done, (name, value) in (
            ("service_intent", "service_confirmed", FORWARD[0]),
            ("apply_intent", "parameters_confirmed", FORWARD[1]),
        ):
            journal.save({"phase": phase_intent, "boot_id": boot_id, "parameters": current})
            try:
                current = confirm_write(port, name, value, current)
            except Exception:
                journal.save({"phase": "incomplete", "boot_id": boot_id, "failed": name,
                              "parameters": port.snapshot()})
                raise
            journal.save({"phase": phase_done, "boot_id": boot_id, "parameters": current})
        errors = profile_errors(readback, current, "web-manual")
        if errors:
            journal.save({"phase": "incomplete", "boot_id": boot_id, "parameters": current})
            raise RuntimeError("WEB MANUAL profile mismatch: " + ",".join(errors))
        return {"phase": "parameters_confirmed", "parameters": current, "lua_restart_required": True}
    if action == "to-hold-only":
        row = journal.load()
        if not row or row.get("phase") != "parameters_confirmed":
            raise RuntimeError("HOLD-only return requires a confirmed WEB MANUAL parameter window")
        evidence = port.read_evidence()
        errors = profile_errors(readback, evidence["parameters"], "web-manual")
        if errors:
            raise RuntimeError("WEB MANUAL profile mismatch: " + ",".join(errors))
        if evidence.get("lua_matches") is not True:
            raise RuntimeError("Active FC Lua does not match the WEB MANUAL candidate")
        current = restore_hold_only(port, journal, boot_id)
        return {"phase": "hold_only_confirmed", "parameters": current, "lua_restart_required": True}
    if action == "recover-hold-only":
        if not journal.unfinished() and (journal.load() or {}).get("phase") != "hold_only_confirmed":
            current = port.read_parameters()
            if not profile_errors(readback, current, "hold-only"):
                journal.save({"phase": "hold_only_confirmed", "boot_id": boot_id, "parameters": current})
                return {"phase": "hold_only_confirmed", "parameters": current, "lua_restart_required": True}
        try:
            current = restore_hold_only(port, journal, boot_id)
        except Exception:
            journal.save({"phase": "incomplete", "boot_id": boot_id, "parameters": port.snapshot()})
            raise
        return {"phase": "hold_only_confirmed", "parameters": current, "lua_restart_required": True}
    raise RuntimeError("Unknown profile action")


class LivePort:
    def __init__(self, readback, link):
        self.readback = readback
        self.link = link
        self.last = None

    def snapshot(self):
        return dict(self.last or {})

    def wait_hold_lease(self):
        time.sleep(HOLD_LEASE_S)

    def read_parameter(self, name):
        if name not in self.readback.PARAMS:
            raise RuntimeError("Parameter is outside the profile set")
        value = self.link.parameter(name)
        if self.last is not None:
            self.last[name] = value
        return value

    def read_parameters(self):
        values = {name: self.read_parameter(name) for name in self.readback.PARAMS}
        self.last = values
        return values

    def set_parameter(self, name, value):
        if name not in WRITABLE or value not in (0.0, 1.0, 3.0):
            raise RuntimeError("Parameter write is outside the two profile values")
        if name == "UGVB_SERVICE" and value not in (0.0, 3.0):
            raise RuntimeError("UGVB_SERVICE write is outside the two profiles")
        if name == "UGVB_APPLY_ONLY" and value not in (0.0, 1.0):
            raise RuntimeError("UGVB_APPLY_ONLY write is outside the two profiles")
        self.link.guard()
        self.link.operation_deadline = min(self.link.deadline, time.monotonic() + 3)
        self.link.sender.param_set_send(1, 1, name.encode("ascii"), float(value), 9)
        discarded = None
        drain_until = min(self.link.deadline, time.monotonic() + 1.0)
        while time.monotonic() < drain_until:
            remaining = drain_until - time.monotonic()
            if remaining <= 0:
                break
            quiet = 0.2 if discarded is not None else remaining
            self.link.operation_deadline = min(self.link.deadline, time.monotonic() + quiet)
            try:
                discarded = self.link.receive(
                    lambda message: self.readback.param_value(message, name))
            except TimeoutError:
                break
        import termios
        termios.tcflush(self.link.fd, termios.TCIFLUSH)
        self.link.parser = self.link.dialect.MAVLink(None)
        self.link.parser.robust_parsing = True
        if discarded is None:
            raise RuntimeError("PARAM_SET echo was not observed; confirmation is ambiguous")
        # The discarded PARAM_SET echo is not confirmation. The caller issues a new read.

    def read_evidence(self):
        import termios

        termios.tcflush(self.link.fd, termios.TCIFLUSH)
        self.link.operation_deadline = min(self.link.deadline, time.monotonic() + 4)
        self.link.receive(lambda message: True if message.get_type() == "HEARTBEAT" else None)
        params = self.read_parameters()
        capabilities, flight_sw_version = self.link.autopilot_version()
        if not self.readback.firmware_ok(flight_sw_version):
            raise RuntimeError("Firmware is not confirmed Rover 4.7.2")
        if capabilities & self.readback.FTP_CAPABILITY == 0:
            raise RuntimeError("FC does not advertise MAVFTP capability 0x20")
        listing = {path: self.readback.list_directory(self.link, path) for path in self.readback.DIRECTORIES}
        sizes = self.readback.require_brake_files(
            listing[self.readback.DIRECTORIES[0]], listing[self.readback.DIRECTORIES[1]])
        files = {}
        for path, key in (
            ("/APM/scripts/ugv_brake.lua", "ugv_brake.lua"),
            ("/APM/scripts/modules/rc_arbiter.lua", "rc_arbiter.lua"),
            ("/APM/scripts/modules/web_manual_command.lua", "web_manual_command.lua"),
        ):
            size, digest, matched = self.readback.read_file(self.link, path, sizes[key])
            files[path] = {"bytes": size, "sha256": digest, "matches_candidate": matched}
        self.link.guard()
        return {
            "parameters": params,
            "files": files,
            "lua_matches": all(item["matches_candidate"] for item in files.values()),
        }


def run_live(action, flags):
    readback = readback_module()
    base = readback.load_base()
    recorder, _ = base.load_recorder(readback.recorder_path())
    from pymavlink.dialects.v20 import ardupilotmega
    import termios

    boot_id = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    journal = Journal(JOURNAL)
    with base.session_lock():
        base.trusted_socket_helper()
        base.socket_identity(base.SOCKET)
        before = base.prove_active()
        first = base.guarded_sample(recorder, modes=(readback.HOLD,))
        if first["owner_pid"] != before[0]:
            raise RuntimeError("Owner changed before stop")
        for name in base.SIGNALS:
            base.signal.signal(getattr(base.signal, name), base.interrupted)
        result = None
        try:
            base.run("systemctl", "stop", base.UNIT, seconds=35)
            with base.exclusive_port(before[2]) as fd:
                termios.tcflush(fd, termios.TCIFLUSH)
                link = readback.Link(ardupilotmega, fd, before[2], base)
                result = transition(LivePort(readback, link), journal, action, flags, boot_id)
        except Exception:
            if journal.load() and journal.load().get("phase") not in {"hold_only_confirmed", None}:
                current = journal.load()
                if current.get("phase") != "incomplete":
                    journal.save(dict(current, phase="incomplete"))
            raise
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
        print("PROFILE_PARAMETERS_PASS", flush=True)
        print("LUA_RESTART_REQUIRED", flush=True)
        print("RELEASE_FORBIDDEN", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("to-web-manual", "to-hold-only", "recover-hold-only"))
    parser.add_argument("--profile-transition-admitted", action="store_true")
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
        run_live(args.action, flags)
    except (RuntimeError, OSError, TimeoutError) as exc:
        parser.exit(1, f"Profile transition: {exc}\n")


if __name__ == "__main__":
    main()
