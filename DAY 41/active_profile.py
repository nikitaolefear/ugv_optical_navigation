"""Confirm the Lua branch that is actually running.

Parameter match, file SHA256, COMMAND_ACK, PWM, and millis/SYSTEM_TIME
correlation are not proof of a new Lua session. Confirmation requires a
fresh UGVB_PROFILE status text from the observability candidate that
carries this Lua state's session token, is strictly after the SYSTEM_TIME
sampled before MAV_CMD_SCRIPTING, is clock-correlated with SYSTEM_TIME
from FC 1/1, and arrives after this observation window opened. The
accepted ugv_brake.lua does not emit that text. This tool does not deploy
Lua, write parameters, restart scripting, release brakes, or remove
inhibit.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import time

import lua_restart as restart
import web_manual_profile_transition as profile

HERE = Path(__file__).resolve().parent
CANDIDATE = HERE / "candidate" / "ugv_brake.lua"
CANDIDATE_SHA256 = "626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217"
ACCEPTED_SHA256 = "e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7"
MODULE_SHA256 = {
    "/APM/scripts/modules/rc_arbiter.lua": "21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946",
    "/APM/scripts/modules/web_manual_command.lua": "727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d",
}
EXPECTED = {"hold-only": "APPLY_ONLY", "web-manual": "WEB_MANUAL"}
FRESH_SECONDS = 2.0
CLOCK_MS = int(FRESH_SECONDS * 1000)
OBSERVE_SECONDS = 3.0
APPLY_PWM = 999
ADMISSION = (
    "active_profile_admitted",
    "owner_down_admitted",
    "traction_isolated",
    "platform_fixed",
    "independent_stop_reachable",
    "brakes_physically_clamped",
)
CLOSED_PHASES = {"active_profile_unconfirmed", "active_profile_confirmed"}


def require_admission(flags):
    missing = [name for name in ADMISSION if flags.get(name) is not True]
    if missing:
        raise RuntimeError("Operator admission incomplete: " + ",".join(missing))


def closed(reason):
    return {
        "confirmed": False,
        "status": "ACTIVE_PROFILE_UNCONFIRMED",
        "reason": reason,
        "release_permitted": False,
        "movement": False,
        "inhibit_removal": False,
        "retry": False,
    }


def parse_profile_text(text):
    if not isinstance(text, str):
        return None
    parts = text.split()
    if not parts or parts[0] != "UGVB_PROFILE":
        return None
    if not parts[-1].isdigit():
        return None
    if len(parts) == 3:
        return {"branch": parts[1], "ready": True, "millis": int(parts[2]), "session": None}
    if len(parts) == 4:
        if parts[2] == "NOT_READY":
            return {"branch": parts[1], "ready": False, "millis": int(parts[3]), "session": None}
        if parts[2].isdigit():
            return {
                "branch": parts[1],
                "ready": True,
                "session": int(parts[2]),
                "millis": int(parts[3]),
            }
        return None
    if len(parts) == 5 and parts[2] == "NOT_READY" and parts[3].isdigit():
        return {
            "branch": parts[1],
            "ready": False,
            "session": int(parts[3]),
            "millis": int(parts[4]),
        }
    return None


def _clock_correlated(parsed, fc_time):
    if not isinstance(fc_time, int) or fc_time < 0:
        return False
    millis = parsed.get("millis")
    token = parsed.get("session")
    if not isinstance(millis, int) or not isinstance(token, int):
        return False
    if millis < token:
        return False
    return abs(millis - fc_time) <= CLOCK_MS


def confirm(profile_name, observation):
    expected = EXPECTED.get(profile_name)
    if expected is None:
        return closed("unknown profile")
    if observation.get("timeout") is True:
        return closed("restart timeout")
    if observation.get("lua_error"):
        return closed("Lua initialization failure")
    # COMMAND_ACK is ignored. It is not proof of a scripting restart.
    if observation.get("window_opened") is not True:
        return closed("observation window is not open")
    opened = observation.get("window_opened_at")
    decided = observation.get("decided_at")
    if not isinstance(opened, (int, float)) or not isinstance(decided, (int, float)):
        return closed("observation time is missing")
    if decided < opened:
        return closed("observation time is stale")
    session = observation.get("session")
    fc_time = observation.get("fc_time_boot_ms")
    fresh = []
    stale = False
    init_failed = False
    for message in observation.get("messages") or ():
        parsed = parse_profile_text(message.get("text"))
        if parsed is None:
            continue
        received = message.get("received_at")
        if not isinstance(received, (int, float)):
            stale = True
            continue
        if received <= opened or decided - received > FRESH_SECONDS:
            stale = True
            continue
        if parsed.get("ready") is False:
            init_failed = True
        fresh.append((message, parsed))
    if init_failed:
        return closed("Lua initialization failure")
    if observation.get("restart_confirmed") is not True:
        return closed("restart is not confirmed")
    if not isinstance(session, int) or session < 0:
        return closed("stale profile evidence")
    floor = observation.get("session_floor_ms")
    if not isinstance(floor, int) or floor < 0 or session <= floor:
        return closed("stale profile evidence")
    tokened = []
    for message, parsed in fresh:
        token = parsed.get("session")
        if not isinstance(token, int) or token != session:
            stale = True
            continue
        if message.get("session") not in (None, session):
            stale = True
            continue
        if not _clock_correlated(parsed, fc_time):
            stale = True
            continue
        tokened.append(parsed)
    if not tokened:
        return closed("stale profile evidence" if stale else "missing profile evidence")
    branches = {item["branch"] for item in tokened}
    if len(branches) != 1:
        return closed("incorrect profile")
    chosen = tokened[-1]
    if chosen["branch"] != expected:
        return closed("incorrect profile")
    if chosen["ready"] is not True:
        return closed("Lua initialization failure")
    return {
        "confirmed": True,
        "status": "ACTIVE_PROFILE_CONFIRMED",
        "branch": chosen["branch"],
        "session": session,
        "release_permitted": False,
        "movement": False,
        "inhibit_removal": False,
        "retry": False,
    }


def observe(port, journal, flags, profile_name):
    require_admission(flags)
    if restart.release_permitted() or restart.traction_permitted():
        raise RuntimeError("Traction or RELEASE permission is closed")
    row = journal.load()
    if row and row.get("phase") in CLOSED_PHASES:
        raise RuntimeError("Active profile observation is not retried")
    if not row or row.get("phase") != "lua_restart_confirmed" or row.get("profile") != profile_name:
        raise RuntimeError("Active profile observation requires a confirmed Lua restart")
    try:
        evidence = port.read_observation(profile_name)
        evidence["session_floor_ms"] = row.get("restart_before_boot_ms")
        if evidence.get("restart_confirmed") is not True:
            evidence["restart_confirmed"] = row.get("phase") == "lua_restart_confirmed"
        if evidence.get("candidate_matches") is not True:
            raise RuntimeError("Observability candidate is not the running file")
        if evidence.get("pwm") != [APPLY_PWM, APPLY_PWM]:
            raise RuntimeError("Brake outputs are not confirmed at APPLY")
        result = confirm(profile_name, evidence)
        if result["confirmed"] is not True:
            raise RuntimeError(result["reason"])
    except Exception:
        current = journal.load() or row
        journal.save(dict(current, phase="active_profile_unconfirmed", profile=profile_name))
        raise
    journal.save(dict(row, phase="active_profile_confirmed", profile=profile_name,
                      branch=result["branch"]))
    return result


class LivePort:
    def __init__(self, readback, link):
        self.readback = readback
        self.link = link
        self.inner = restart.LivePort(readback, link, None, None)

    def read_observation(self, profile_name):
        evidence = self.inner.read_restart_evidence(profile_name)
        files = profile.LivePort(self.readback, self.link).read_evidence()["files"]
        candidate = self._candidate_matches(files)
        collected = self._collect_status()
        tokened = []
        for message in collected["messages"]:
            parsed = parse_profile_text(message.get("text"))
            if parsed and isinstance(parsed.get("session"), int):
                tokened.append(parsed)
        sessions = {item["session"] for item in tokened}
        session = next(iter(sessions)) if len(sessions) == 1 else None
        fc_time = collected.get("fc_time_boot_ms")
        clock_ok = any(_clock_correlated(item, fc_time) for item in tokened)
        initialized = (
            collected.get("lua_error") is None
            and isinstance(session, int)
            and clock_ok
        )
        return {
            "restart_confirmed": initialized,
            "window_opened": True,
            "window_opened_at": collected["opened"],
            "decided_at": collected["decided"],
            "session": session,
            "fc_time_boot_ms": fc_time,
            "messages": collected["messages"],
            "lua_error": collected["lua_error"],
            "timeout": collected["timeout"] and not collected["messages"],
            "candidate_matches": candidate,
            "pwm": evidence.get("pwm"),
            "profile_matches": evidence.get("profile_matches"),
            "command_ack": None,
        }

    def _collect_status(self):
        import termios

        termios.tcflush(self.link.fd, termios.TCIFLUSH)
        self.link.parser = self.link.dialect.MAVLink(None)
        self.link.parser.robust_parsing = True
        opened = time.monotonic()
        seen = {
            "messages": [],
            "lua_error": None,
            "fc_time_boot_ms": None,
            "opened": opened,
            "timeout": False,
        }

        def match(message):
            kind = message.get_type()
            if kind == "SYSTEM_TIME":
                seen["fc_time_boot_ms"] = int(message.time_boot_ms)
                return None
            if kind != "STATUSTEXT":
                return None
            text = message.text
            if isinstance(text, bytes):
                text = text.decode("ascii", errors="replace")
            text = text.rstrip("\0")
            if text.startswith("Lua:"):
                seen["lua_error"] = text
                return seen
            parsed = parse_profile_text(text)
            if parsed is None:
                return None
            row = {"text": text, "received_at": time.monotonic()}
            token = parsed.get("session")
            if isinstance(token, int):
                row["session"] = token
            seen["messages"].append(row)
            return None

        try:
            self.link.guard()
            self.link.operation_deadline = min(self.link.deadline, opened + OBSERVE_SECONDS)
            self.link.receive(match)
        except TimeoutError:
            seen["timeout"] = True
        seen["decided"] = time.monotonic()
        return seen

    def _candidate_matches(self, files):
        digest = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
        if digest != CANDIDATE_SHA256:
            return False
        brake = (files.get("/APM/scripts/ugv_brake.lua") or {}).get("sha256")
        if brake != CANDIDATE_SHA256 or brake == ACCEPTED_SHA256:
            return False
        return all((files.get(path) or {}).get("sha256") == expected
                   for path, expected in MODULE_SHA256.items())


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
                port = LivePort(readback, link)
                result = observe(port, journal, flags, profile_name)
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
        print("ACTIVE_PROFILE_CONFIRMED", flush=True)
        print("RELEASE_FORBIDDEN", flush=True)
        print("MOVEMENT_FALSE", flush=True)
        print("INHIBIT_REMAINS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("profile", choices=("web-manual", "hold-only"))
    parser.add_argument("--active-profile-admitted", action="store_true")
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
        print("ACTIVE_PROFILE_UNCONFIRMED", flush=True)
        print("RELEASE_FORBIDDEN", flush=True)
        print("MOVEMENT_FALSE", flush=True)
        print("INHIBIT_REMAINS", flush=True)
        parser.exit(1, f"Active profile: {exc}\n")


if __name__ == "__main__":
    main()
