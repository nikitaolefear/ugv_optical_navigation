"""Offline DAY42 live-install planner. Does not touch the rover.

A later admitted window may execute the prepared path. This module refuses
live install unless every remaining admission is present. Defaults stay closed.
"""
from __future__ import annotations

REQUIRED_ADMISSIONS = (
    'live_install_admitted',
    'owner_update_admitted',
    'lua_swap_admitted',
    'lua_restart_admitted',
    'owner_restart_admitted',
    'traction_isolated',
    'platform_fixed',
    'brakes_physically_clamped',
    'independent_stop_reachable',
    'operator_present',
    'hold_disarmed_confirmed',
    'stop_latched_confirmed',
    'sudo_n_ready',
)

PARAM_SET_ADMISSION = 'param_set_apply_only_admitted'
LIVE_TX_ADMISSION = 'live_tx_admitted'

AUTOLOAD_LUA = '/APM/scripts/ugv_brake.lua'
FORBIDDEN_AUTOLOAD = '/APM/scripts/ugv_stop_cutoff.lua'
OWNER_TICK_SITE = 'hold_runner.owner_tick after brake.tick(fd)'
START_HOLD_ONLY = '/usr/local/libexec/ugv/start_hold_only.py'
OWNER_HOLD_RUNNER = '/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py'


def existing_lua_installer_requires_param_set() -> dict:
    return {
        'web_direct_lua_install': False,
        'web_direct_lua_install_reads_apply_only': True,
        'install_web_release_15s_force_apply_only': True,
        'no_param_set_path': (
            'If UGVB_APPLY_ONLY is already 1 and UGVB_SERVICE is already 0, '
            'DAY 30/web-direct-lua-install.py can swap ugv_brake.lua without PARAM_SET. '
            'DAY 30/install-web-release-15s.sh force_apply_only does PARAM_SET and must not be used '
            'unless a separate PARAM_SET admission exists.'
        ),
    }


def evaluate_install_plan(admission: dict | None = None, snapshot: dict | None = None) -> dict:
    admission = admission if isinstance(admission, dict) else {}
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    missing = [name for name in REQUIRED_ADMISSIONS if admission.get(name) is not True]
    reasons = []
    if missing:
        reasons.append('REMAINING_LIVE_ADMISSION_REQUIRED')
    if snapshot.get('hold') is not True or snapshot.get('disarmed') is not True:
        reasons.append('HOLD_DISARMED_REQUIRED')
    if snapshot.get('stop_latch') is not True:
        reasons.append('STOP_LATCH_REQUIRED')
    if snapshot.get('apply_only') is not True or snapshot.get('service') not in (0, 0.0):
        if admission.get(PARAM_SET_ADMISSION) is not True:
            reasons.append('PARAM_SET_APPLY_ONLY_ADMISSION_REQUIRED')
    if admission.get(LIVE_TX_ADMISSION) is not True:
        reasons.append('LIVE_TX_SEPARATE_ADMISSION_REQUIRED')
    blocked = bool(reasons)
    return {
        'status': 'BLOCKED' if blocked else 'READY_FOR_LATER_ADMITTED_INSTALL',
        'live_install': 'NOT_RUN',
        'live_tx_default': False,
        'autoload_lua': AUTOLOAD_LUA,
        'forbidden_second_autoload': FORBIDDEN_AUTOLOAD,
        'owner_tick_site': OWNER_TICK_SITE,
        'start_hold_only': START_HOLD_ONLY,
        'owner_hold_runner': OWNER_HOLD_RUNNER,
        'param_set': existing_lua_installer_requires_param_set(),
        'missing_admissions': missing,
        'reasons': reasons,
        'lua_restart_requires_pwm': [999, 999],
        'owner_restart_requires_pwm': [999, 999],
        'live_motion': 'BLOCKED',
        'forbidden': ['ARM', 'RELEASE', 'STOP RESET', 'movement', 'physical STOP retest'],
    }
