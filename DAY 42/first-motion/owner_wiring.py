"""Production Owner wiring for the existing serial tick.

Attaches after the Owner tick, which already calls brake.tick(fd). Does not
open a second serial port, ARM, RELEASE, or remove inhibit. Default HOLD-only
keeps milliduty at 0. Missing telemetry, permission, or inhibit proof blocks
traction.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from owner_loop import attach_production_traction, bind_serial_tick  # noqa: E402
from owner_traction_transport import TractionRefused  # noqa: E402
from profile_alignment import evaluate as evaluate_profile  # noqa: E402


def _status(production) -> dict:
    if production is None:
        return {}
    getter = getattr(production, 'status', None)
    if not callable(getter):
        return {}
    try:
        status = getter(0, 'owner', 'traction-snapshot')
    except TypeError:
        try:
            status = getter()
        except Exception:
            return {}
    except Exception:
        return {}
    return status if isinstance(status, dict) else {}


def _inhibit_active(inhibit_file, status: dict) -> bool:
    if status.get('inhibit') is True:
        return True
    if inhibit_file and os.path.isfile(inhibit_file):
        return True
    if status.get('inhibit') is False and inhibit_file and not os.path.isfile(inhibit_file):
        return False
    return True


def build_traction_snapshot(*, production=None, brake=None, nav=None, diagnostics=None,
                            inhibit_file=None, hold_only=True, admissions=None) -> dict:
    status = _status(production)
    nav_snap = nav.snapshot() if nav is not None and hasattr(nav, 'snapshot') else {}
    if not isinstance(nav_snap, dict):
        nav_snap = {}
    admissions = admissions if isinstance(admissions, dict) else {}
    hold = True if hold_only else getattr(brake, 'hold_only', True) is not False
    profile = evaluate_profile({
        'hold_only': hold,
        'apply_only': status.get('apply_only', 1 if hold else None),
        'service': status.get('service'),
        'mode': status.get('mode'),
        'armed': status.get('armed') is True,
        'stop': status.get('stop_latch') is not False,
        'cutoff_active': admissions.get('cutoff_active') is not False,
        'web_manual_active': status.get('web_manual_active') is True,
        'mission_lua': admissions.get('mission_lua') is True,
        'movement_permission': status.get('movement_allowed') is True,
        'inhibit': _inhibit_active(inhibit_file, status),
        'brake_physical': admissions.get('brake_physical'),
        'brake_observation': admissions.get('brake_observation'),
        'steering': 0,
        'duty_limit': admissions.get('duty_limit', 0.05),
        'traction_permit_active': admissions.get('traction_permit_active') is True,
    })
    pose_fresh = nav_snap.get('pose_fresh') is True
    snapshot = {
        'fault': status.get('storage_fault') is True or getattr(diagnostics, 'fault', False) is True,
        'telemetry_fresh': status.get('heartbeat_fresh') is True or status.get('telemetry_fresh') is True,
        'operator_admission': admissions.get('operator_admission') is True,
        'deployment_accepted': admissions.get('deployment_accepted') is True,
        'mission_admission': admissions.get('mission_admission') is True,
        'cutoff_active': admissions.get('cutoff_active') is not False,
        'owner_fresh': admissions.get('owner_fresh') is True,
        'rc_fresh': admissions.get('rc_fresh') is True,
        'mode': status.get('mode'),
        'movement_permission': (
            status.get('movement_allowed') is True and profile['traction_allowed']
            and admissions.get('cutoff_active') is False
        ),
        'pose_fresh': pose_fresh,
        'release_active': status.get('release_active') is True,
        'hardware_repair_confirmed': admissions.get('hardware_repair_confirmed') is True,
        'inhibit': _inhibit_active(inhibit_file, status),
        'brake_physical': admissions.get('brake_physical'),
        'brake_observation': admissions.get('brake_observation'),
        'pwm_is_proof': False,
        'ack_is_proof': False,
        's_m': nav_snap.get('s_m'),
        'speed_m_s': nav_snap.get('speed_m_s', 0.0),
        'yaw_rad': nav_snap.get('yaw_rad', 0.0),
        'steering': 0,
        'profile': profile['profile'],
        'profile_blocks': list(profile['blocks']),
        'duty_limit': profile.get('duty_limit', admissions.get('duty_limit', 0.05)),
        'traction_permit_active': admissions.get('traction_permit_active') is True,
    }
    if not profile['traction_allowed']:
        snapshot['movement_permission'] = False
    elif hold and admissions.get('traction_permit_active') is not True:
        snapshot['movement_permission'] = False
    return snapshot


def attach_owner_traction(owner_tick, *, owner, reader, encoder, brake=None, nav=None,
                          diagnostics=None, production=None, inhibit_file=None,
                          hold_only=True, admitted=False, admissions=None, write=None,
                          stop_cutoff=None):
    """Wrap the existing Owner tick. Unadmitted attach leaves the tick unchanged.

    STOP cutoff stays in front of traction. Attach never ARM, RELEASE, or
    STOP RESET. HOLD-only keeps milliduty 0.
    """
    if owner_tick is None:
        raise TractionRefused('OWNER_TICK_REQUIRED')
    if not admitted:
        return owner_tick
    if owner is None or reader is None or encoder is None:
        raise TractionRefused('OWNER_REQUIRED')
    if stop_cutoff is None:
        raise TractionRefused('STOP_CUTOFF_REQUIRED')
    loop = attach_production_traction(
        owner, encoder=encoder, reader=reader, brake=brake, nav=nav,
        diagnostics=diagnostics, write=write,
    )
    owner.stop_cutoff = stop_cutoff
    admissions = dict(admissions or {})

    def traction_snapshot():
        last = getattr(stop_cutoff, 'last', None)
        cutoff_active = True
        if isinstance(last, dict):
            decision = last.get('decision') if isinstance(last.get('decision'), dict) else last
            cutoff_active = (last.get('traction_authority') is not True
                             or decision.get('cutoff') is not False)
        snap_admissions = dict(admissions)
        snap_admissions['cutoff_active'] = cutoff_active
        snap_admissions.setdefault('owner_fresh', True)
        return build_traction_snapshot(
            production=production, brake=brake, nav=nav, diagnostics=diagnostics,
            inhibit_file=inhibit_file, hold_only=hold_only, admissions=snap_admissions,
        )

    owner.traction_snapshot = traction_snapshot
    owner.traction_loop = loop
    return bind_serial_tick(owner_tick, loop)
