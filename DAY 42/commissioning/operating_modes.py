"""Concrete modes on existing UGV hardware. No new parts.

Traction stays locked. Live motion stays blocked. Known Lua identity is not
executable inventory.
"""
from __future__ import annotations

try:
    from .lua_known_identity import refuse_inventory_promotion
    from .supervised_brake import evaluate as evaluate_brake
    from .traction_lock import commissioning_allows_traction
except ImportError:
    from lua_known_identity import refuse_inventory_promotion
    from supervised_brake import evaluate as evaluate_brake
    from traction_lock import commissioning_allows_traction

AVAILABLE = (
    'HOLD_APPLY_TRACTION_ISOLATED',
    'WEB_MANUAL_UNPOWERED_REPOSITION',
    'DAY42_PACKAGE_TRACTION_OFF_INSTALL',
    'LISTED_KNOWN_LUA_IDENTITY_CHECK',
)
UNSUPPORTED = (
    'SUPERVISED_MOTION',
    'TRACTION_ENABLED',
    'UNSUPERVISED_RELEASE',
    'CONTINUOUS_BRAKE_CONTROL_WITHOUT_SENSORS',
    'COMPLETE_EXECUTABLE_LUA_INVENTORY',
    'FIRST_MOTION_HOME_2M',
    'SD_CARD_REMOVAL_INVENTORY',
)


def evaluate(*, brake=None, lua=None, now: float = 0.0, traction_isolated=True,
             disarmed=True, stop_latched=True, web_manual_unpowered=False) -> dict:
    brake_status = evaluate_brake(
        brake, now=now, traction_isolated=traction_isolated,
        disarmed=disarmed, stop_latched=stop_latched,
    )
    lua_status = refuse_inventory_promotion(lua) if lua is not None else None
    available = []
    if brake_status.get('hold_apply_ok') is True:
        available.append('HOLD_APPLY_TRACTION_ISOLATED')
    if web_manual_unpowered is True and traction_isolated is True and commissioning_allows_traction() is False:
        available.append('WEB_MANUAL_UNPOWERED_REPOSITION')
    available.append('DAY42_PACKAGE_TRACTION_OFF_INSTALL')
    if lua_status and lua_status.get('listed_known_identity') == 'LISTED_KNOWN_IDENTITY_PASS':
        available.append('LISTED_KNOWN_LUA_IDENTITY_CHECK')
    return {
        'available': tuple(mode for mode in AVAILABLE if mode in available),
        'unsupported': UNSUPPORTED,
        'brake': brake_status,
        'lua': lua_status,
        'traction_allowed': False,
        'live_motion': 'BLOCKED',
        'live_install': False,
        'complete_executable_inventory_pass': False,
    }
