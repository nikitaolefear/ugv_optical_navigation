"""Targeted STOP traction-cutoff check with physically isolated drives.

Does not ARM, RELEASE, STOP RESET, or move. Live execution stays BLOCKED
until a separate operator admission. PWM and ACK are not physical proof.
"""
from __future__ import annotations

REQUIRED_PHYSICAL = (
    'rover_immobile',
    'both_brakes_clamped',
    'cd_isolated',
    'independent_stop_reachable',
    'operator_present',
)


def evaluate_isolated_check(admission: dict | None, snapshot: dict | None = None) -> dict:
    admission = admission if isinstance(admission, dict) else {}
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    missing = [name for name in REQUIRED_PHYSICAL if admission.get(name) is not True]
    reasons = []
    if missing:
        reasons.append('PHYSICAL_CONFIRMATION_REQUIRED')
    if admission.get('cutoff_check_admitted') is not True:
        reasons.append('SEPARATE_CUTOFF_CHECK_ADMISSION_REQUIRED')
    if admission.get('exclusive_window_admitted') is not True:
        reasons.append('EXCLUSIVE_WINDOW_NOT_ADMITTED')
    if snapshot.get('disarmed') is not True:
        reasons.append('DISARMED_REQUIRED')
    if snapshot.get('hold') is not True:
        reasons.append('HOLD_REQUIRED')
    if snapshot.get('stop_latch') is not True:
        reasons.append('STOP_LATCH_REQUIRED')
    if snapshot.get('inhibit') is not True:
        reasons.append('INHIBIT_REQUIRED')
    if snapshot.get('cd_isolated') is not True:
        reasons.append('CD_ISOLATION_REQUIRED')

    blocked = bool(reasons)
    return {
        'status': 'BLOCKED' if blocked else 'READY_FOR_ADMITTED_CHECK',
        'live_check': 'NOT_RUN' if blocked else 'ADMITTED_NOT_EXECUTED',
        'reasons': reasons,
        'missing_physical': missing,
        'observe': [
            'HOLD/DISARMED remains',
            'STOP remains latched',
            'left stick CH3 deflection does not create VESC duty',
            'SERVO1/SERVO3/SERVO4 throttle PWM stay at disarmed/zero command',
            'both VESC C/D stay isolated',
            'GPIO17 STOP keeps APPLY and cutoff latch',
            'no automatic resume after STOP',
        ],
        'forbidden': ['ARM', 'RELEASE', 'STOP RESET', 'movement'],
        'duty_limit': 0.02,
        'forward_back_only': True,
        'auto_resume': False,
        'live_motion': 'BLOCKED',
        'owner_diagnostics_motor_pwm': False,
        'motor_pwm_source_needed': 'SERVO_OUTPUT_RAW under exclusive window',
    }
