"""Offline DAY43 Lua consumer install planner. Does not touch the rover.

Live install stays closed until a separate operator admission. The later
admitted window may swap only /APM/scripts/ugv_brake.lua. PARAM_SET is not
part of this path when APPLY-only is already set.
"""
from __future__ import annotations

AUTOLOAD_LUA = '/APM/scripts/ugv_brake.lua'
FORBIDDEN_AUTOLOAD = (
    '/APM/scripts/ugv_auto_traction.lua',
    '/APM/scripts/ugv_stop_cutoff.lua',
)
CANDIDATE = 'DAY 43/lua_consumer/ugv_brake.lua'
ORIGINAL = 'DAY 43/lua_consumer/backup/ugv_brake.lua'
INSTALLER = 'DAY 30/web-direct-lua-install.py'
ORIGINAL_SHA256 = 'fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8'
PI_ATTESTED = '/var/lib/ugv-day30-4e59f5a/candidate.lua'
PI_BACKUP = '/var/lib/ugv-day43-lua-consumer/backup/ugv_brake.lua.attested'
REQUIRED_ADMISSIONS = (
    'live_install_admitted',
    'lua_swap_admitted',
    'lua_restart_admitted',
    'owner_stop_for_exclusive_serial_admitted',
    'owner_restart_admitted',
    'traction_disabled',
    'platform_fixed',
    'brakes_physically_clamped',
    'independent_stop_reachable',
    'operator_present',
    'hold_disarmed_confirmed',
    'stop_latched_confirmed',
    'sudo_n_ready',
)


def evaluate_install_plan(admission: dict | None = None, snapshot: dict | None = None) -> dict:
    admission = admission if isinstance(admission, dict) else {}
    snapshot = snapshot if isinstance(snapshot, dict) else {}
    missing = [name for name in REQUIRED_ADMISSIONS if admission.get(name) is not True]
    # The existing STOP wire carries cutoff only, and has no admitted permit path.
    reasons = ['OWNER_CONSUMER_TRACTION_AUTHORITY_UNAVAILABLE']
    if missing:
        reasons.append('SEPARATE_LIVE_INSTALL_ADMISSION_REQUIRED')
    if snapshot.get('hold') is not True or snapshot.get('disarmed') is not True:
        reasons.append('HOLD_DISARMED_REQUIRED')
    if snapshot.get('stop_latch') is not True:
        reasons.append('STOP_LATCH_REQUIRED')
    if snapshot.get('apply_only') is not True or snapshot.get('service') not in (0, 0.0):
        reasons.append('APPLY_ONLY_REQUIRED_NO_PARAM_SET')
    blocked = bool(reasons)
    return {
        'status': 'BLOCKED' if blocked else 'READY_FOR_LATER_ADMITTED_INSTALL',
        'live_install': 'NOT_RUN',
        'fc_live_backup': 'NOT_RUN',
        'autoload_lua': AUTOLOAD_LUA,
        'forbidden_second_autoload': list(FORBIDDEN_AUTOLOAD),
        'candidate': CANDIDATE,
        'original': ORIGINAL,
        'original_sha256': ORIGINAL_SHA256,
        'installer': INSTALLER,
        'installer_writes_only': AUTOLOAD_LUA,
        'param_set': False,
        'traction_after_install': 'DISABLED',
        'missing_admissions': missing,
        'reasons': reasons,
        'live_motion': 'BLOCKED',
        'forbidden': ['ARM', 'RELEASE', 'STOP RESET', 'movement', 'PARAM_SET', 'second autoload'],
    }
