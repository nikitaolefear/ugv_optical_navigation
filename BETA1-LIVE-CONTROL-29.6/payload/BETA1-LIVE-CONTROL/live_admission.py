"""Fail-closed LIVE admission. ACK is not physical execution."""
from __future__ import annotations

PROTECTIVE = frozenset(("STOP", "DISARM"))
MOTION = frozenset(("ARM", "START", "PAUSE", "RESUME", "RELEASE"))
LIBRARY = frozenset(("MISSION_SAVE", "MISSION_COPY", "MISSION_DELETE", "MISSION_IMPORT", "PLAN"))


def _flag(env, name):
    return str(env.get(name) or "").strip() == "1"


def admission_from_env(env):
    return {
        "commands": _flag(env, "BETA1_LIVE_COMMANDS"),
        "protective": _flag(env, "BETA1_LIVE_PROTECTIVE"),
        "gateway": _flag(env, "BETA1_LIVE_GATEWAY"),
    }


def owner_ready(status, motion):
    status = status if isinstance(status, dict) else {}
    motion = motion if isinstance(motion, dict) else {}
    if status.get("ok") is not True and status.get("ipc") != "confirmed":
        return False
    command = motion.get("command") if isinstance(motion.get("command"), dict) else motion
    if isinstance(command, dict) and command.get("owner_ready") is True:
        return True
    return status.get("ok") is True or status.get("ipc") == "confirmed"


def motion_ready(admission, status, motion, nav=None):
    if not admission.get("commands") or not admission.get("gateway"):
        return False
    if not owner_ready(status, motion):
        return False
    nav = nav if isinstance(nav, dict) else {}
    if nav.get("owner_ready") is True or nav.get("stage") == "READY":
        return True
    command = motion.get("command") if isinstance(motion.get("command"), dict) else motion
    if isinstance(command, dict) and command.get("motion_ready") is True:
        return True
    return False


def protective_available(admission, status):
    if not admission.get("protective") or not admission.get("gateway"):
        return False
    status = status if isinstance(status, dict) else {}
    return status.get("ok") is True or status.get("ipc") == "confirmed"


def permissions(admission, *, role, status, motion, nav=None):
    motion_ok = motion_ready(admission, status, motion, nav)
    protective_ok = protective_available(admission, status)
    operator = role == "operator"
    out = {}
    for action in ("STOP", "DISARM", "ARM", "START", "PAUSE", "RESUME", "RESET",
                   "SERVICE_ON", "SERVICE_OFF", "APPLY", "RELEASE", "CANCEL"):
        if not operator:
            out[action] = {"allowed": False, "reason": "forbidden"}
        elif action in PROTECTIVE:
            out[action] = {
                "allowed": protective_ok,
                "reason": None if protective_ok else "protective_channel_unavailable",
            }
        elif action in MOTION:
            out[action] = {
                "allowed": motion_ok,
                "reason": None if motion_ok else "physical_admission_unavailable",
            }
        else:
            out[action] = {"allowed": False, "reason": "physical_admission_unavailable"}
    return out
