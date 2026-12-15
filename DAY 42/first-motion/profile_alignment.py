"""WEB MANUAL and autonomous mission profile alignment.

WEB MANUAL stays HOLD/DISARMED with traction 0. The mission profile is a
separate admitted state. Neither profile weakens STOP, DISARMED, duty ±0.02,
or the HOLD-only APPLY lock. Profile change is never automatic.
"""
from __future__ import annotations

WEB_MANUAL = 'WEB_MANUAL'
MISSION = 'MISSION'
HOLD_ONLY = 'HOLD_ONLY'
UNKNOWN = 'UNKNOWN'

HOLD_MODE = 4
MANUAL_MODE = 0
GUIDED_MODE = 15
DUTY_LIMIT = 0.05
HARD_CEILING = 0.15


def classify(snapshot: dict | None) -> str:
    snap = snapshot if isinstance(snapshot, dict) else {}
    apply_only = snap.get('apply_only')
    service = snap.get('service')
    hold_only = snap.get('hold_only')
    mode = snap.get('mode')
    if hold_only is True or apply_only == 1:
        return HOLD_ONLY
    if service == 3 and apply_only == 0 and mode == HOLD_MODE:
        return WEB_MANUAL
    if (service == 0 and apply_only == 0 and mode == GUIDED_MODE
            and snap.get('mission_lua') is True):
        return MISSION
    return UNKNOWN


def evaluate(snapshot: dict | None) -> dict:
    snap = snapshot if isinstance(snapshot, dict) else {}
    profile = classify(snap)
    blocks = []
    if snap.get('stop') is not False:
        blocks.append('STOP')
    if snap.get('cutoff_active') is not False:
        blocks.append('STOP_CUTOFF')
    if snap.get('mode') == MANUAL_MODE and snap.get('cutoff_active') is not False:
        blocks.append('NATIVE_MANUAL_THROTTLE_PATH')
    duty_limit = snap.get('duty_limit', DUTY_LIMIT)
    try:
        duty_limit = float(duty_limit)
    except (TypeError, ValueError):
        duty_limit = DUTY_LIMIT
        blocks.append('DUTY_LIMIT')
    if not (0 < duty_limit <= HARD_CEILING + 1e-12):
        blocks.append('DUTY_LIMIT')
        duty_limit = DUTY_LIMIT
    if snap.get('steering') not in (None, 0, 0.0):
        blocks.append('TURN_FORBIDDEN')
    if profile == HOLD_ONLY:
        blocks.append('HOLD_ONLY')
    if profile == WEB_MANUAL:
        # WEB MANUAL stays traction-zero unless a short traction permit is active
        # (handled by Lua + Owner permit wire; profile still reports WEB_MANUAL).
        if snap.get('traction_permit_active') is not True:
            blocks.append('WEB_MANUAL_TRACTION_ZERO')
        if snap.get('mode') != HOLD_MODE and snap.get('traction_permit_active') is not True:
            blocks.append('WEB_MANUAL_HOLD_REQUIRED')
        if snap.get('armed') is True and snap.get('traction_permit_active') is not True:
            blocks.append('WEB_MANUAL_DISARMED_REQUIRED')
    if profile == MISSION:
        if snap.get('web_manual_active') is True and snap.get('traction_permit_active') is not True:
            blocks.append('WEB_MANUAL_ACTIVE')
        if snap.get('mode') != GUIDED_MODE:
            blocks.append('MISSION_GUIDED_REQUIRED')
        if snap.get('armed') is not True:
            blocks.append('DISARMED_GATE')
        if snap.get('apply_only') == 1:
            blocks.append('APPLY_ONLY')
    if profile == UNKNOWN:
        blocks.append('PROFILE_UNCONFIRMED')
    if snap.get('auto_transition') is True:
        blocks.append('PROFILE_TRANSITION_NOT_AUTOMATIC')
    permit_session = snap.get('traction_permit_active') is True
    traction_allowed = (
        (
            (profile == MISSION and not blocks)
            or (permit_session and snap.get('mode') == GUIDED_MODE
                and snap.get('armed') is True
                and 'STOP' not in blocks and 'STOP_CUTOFF' not in blocks)
        )
        and snap.get('movement_permission') is True
        and snap.get('inhibit') is False
        and snap.get('brake_physical') in ('RELEASED', 'READY')
        and snap.get('brake_observation') == 'OPERATOR_PHYSICAL'
    )
    return {
        'profile': profile,
        'blocks': blocks,
        'traction_allowed': traction_allowed,
        'web_manual_traction': 0,
        'duty_limit': duty_limit,
        'auto_resume': False,
        'auto_transition': False,
    }


def mission_blocked_by_web_manual(snapshot: dict | None) -> bool:
    view = evaluate(snapshot)
    return view['profile'] == WEB_MANUAL or 'WEB_MANUAL_ACTIVE' in view['blocks']
