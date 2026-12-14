"""Single traction arbiter for the merged ugv_brake.lua candidate.

This is the offline contract of the Lua arbiter. It does not talk to the rover.
Command clamp ±0.02 is not a VESC hardware duty guarantee.
"""
from __future__ import annotations

import math

DUTY_LIMIT = 0.02
DUTY_SCALE = 10000
MAX_MILLI = 200
HOLD_MODE = 4
MANUAL_MODE = 0
APPLY_PWM = 999
LEASE_MS = 350


def _finite_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def clamp_command_duty(milli) -> float:
    if not _finite_int(milli):
        return 0.0
    if milli < -MAX_MILLI or milli > MAX_MILLI:
        return 0.0
    duty = milli / float(DUTY_SCALE)
    if duty > DUTY_LIMIT:
        return DUTY_LIMIT
    if duty < -DUTY_LIMIT:
        return -DUTY_LIMIT
    return duty


def ch3_conflict(ctx: dict) -> bool:
    if ctx.get('rc_valid') is not True:
        return False
    if ctx.get('rcmap_throttle') != 3:
        return True
    trim = ctx.get('rc3_trim')
    deadzone = ctx.get('rc3_dz')
    pwm = ctx.get('ch3_pwm')
    if not isinstance(trim, (int, float)) or not isinstance(deadzone, (int, float)):
        return True
    if not isinstance(pwm, (int, float)) or pwm < 800 or pwm > 2200:
        return True
    return abs(pwm - trim) > min(deadzone, 50)


def brake_command_applied(ctx: dict) -> bool:
    left = ctx.get('left_pwm')
    right = ctx.get('right_pwm')
    if not isinstance(left, (int, float)) or not isinstance(right, (int, float)):
        return True
    apply_left = ctx.get('left_apply', APPLY_PWM)
    apply_right = ctx.get('right_apply', APPLY_PWM)
    return left == apply_left or right == apply_right or left == APPLY_PWM or right == APPLY_PWM


def traction_blocked(ctx: dict | None) -> bool:
    ctx = ctx if isinstance(ctx, dict) else {}
    if ctx.get('cutoff_latched') is not False:
        return True
    if ctx.get('apply_only') == 1:
        return True
    if ctx.get('service') not in (0, 0.0):
        return True
    if ctx.get('armed') is not True:
        return True
    mode = ctx.get('mode')
    if mode == HOLD_MODE or mode != MANUAL_MODE:
        return True
    if brake_command_applied(ctx):
        return True
    if ch3_conflict(ctx):
        return True
    options = ctx.get('rc_options')
    if not isinstance(options, (int, float)) or (int(options) & 2) == 0:
        return True
    if ctx.get('inhibit') is not False:
        return True
    if ctx.get('brake_hold_only') is not False:
        return True
    if ctx.get('tx_off') is not True:
        return True
    if ctx.get('stop_latch') is not False:
        return True
    return False


def arbitrate(ctx: dict | None) -> dict:
    ctx = ctx if isinstance(ctx, dict) else {}
    blocked = traction_blocked(ctx)
    milli = ctx.get('milliduty')
    age = ctx.get('milliduty_age_ms')
    fresh = (
        _finite_int(milli)
        and isinstance(age, (int, float))
        and not isinstance(age, bool)
        and math.isfinite(age)
        and 0 <= age < LEASE_MS
    )
    duty = 0.0
    source = 'NONE'
    if not blocked and fresh:
        duty = clamp_command_duty(milli)
        source = 'UGVTRACTN1'
    return {
        'duty': duty,
        'blocked': blocked or duty == 0.0 and source == 'NONE',
        'source': source if not blocked else 'NONE',
        'elrs_command': False,
        'owner_web_traction': 0.0,
        'auto_wire': 'UGVTRACTN1',
        'command_clamp': DUTY_LIMIT,
        'hardware_duty_guarantee': False,
        'auto_resume': False,
    }
