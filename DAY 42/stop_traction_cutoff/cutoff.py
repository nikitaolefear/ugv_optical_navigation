"""Fail-closed STOP traction cutoff for both VESC command paths.

Native ELRS MANUAL on Rover 4.7.2 calls g2.motors.set_throttle() from the
left stick. Brake Lua owns SERVO5/6 only. vehicle:set_steering_and_throttle()
works only in GUIDED and cannot intercept MANUAL.

The cutoff that existing hardware can actually command is:
- STOP latch
- HOLD, which zeros throttle in ModeHold::update()
- DISARM, which makes set_throttle() ignore the stick and output() force
  throttle 0
- milliduty 0 on the Owner traction wire
- physical C/D isolation until a later live check

Unknown, stale, or conflicting evidence is CUTOFF. STOP is terminal.
Automatic resume is forbidden. Duty stays within ±0.02. Steering stays 0.
"""
from __future__ import annotations

import math

# Local ±0.02 duty cap. Runtime does not import DAY 34 modules.
DUTY_LIMIT = 0.02
HOLD_MODE = 4
MANUAL_MODE = 0
GUIDED_MODE = 15
ALLOWED_DIRECTIONS = ('HOLD', 'FORWARD', 'REVERSE')


class CutoffDecision(dict):
    pass


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def native_manual_conflict() -> dict:
    """Record the native MANUAL vs project STOP conflict. Not a live proof."""
    return {
        'native_manual_path': 'ModeManual::update -> g2.motors.set_throttle',
        'brake_lua_intercepts_throttle': False,
        'gpio17_path': 'Pi -> Owner -> brake APPLY',
        'gpio17_cuts_vesc_commands': False,
        'lua_set_steering_and_throttle_overrides_manual': False,
        'lua_set_steering_and_throttle_requires': 'GUIDED',
        'mot_thr_max_is_vesc_duty_limit': False,
        'resolution': (
            'STOP must force HOLD and DISARM. HOLD zeros throttle. '
            'DISARM makes set_throttle ignore the left stick and zeros motor output. '
            'Brake APPLY alone is not traction cutoff.'
        ),
    }


def _cap_duty(duty) -> float:
    if not _finite(duty):
        return 0.0
    value = float(duty)
    if value > DUTY_LIMIT:
        return 0.0
    if value < -DUTY_LIMIT:
        return 0.0
    return value


def evaluate_cutoff(ctx: dict | None) -> CutoffDecision:
    """Return a fail-closed cutoff decision for both VESC command channels."""
    ctx = ctx if isinstance(ctx, dict) else {}
    reasons: list[str] = []

    stop = ctx.get('stop_latch')
    if stop is not False:
        reasons.append('STOP')
    if ctx.get('gpio17_fresh') is not True:
        reasons.append('GPIO17_STALE')
    if ctx.get('gpio17_released') is not True:
        reasons.append('GPIO17_STOP')
    if ctx.get('inhibit') is not False:
        reasons.append('INHIBIT')
    if ctx.get('disarmed') is not True:
        reasons.append('ARMED_OR_UNKNOWN')
    if ctx.get('hold') is not True:
        reasons.append('NOT_HOLD')
    if ctx.get('owner_fresh') is not True:
        reasons.append('OWNER_STALE')
    if ctx.get('rc_fresh') is not True:
        reasons.append('RC_LOST')
    if ctx.get('telemetry_fresh') is not True:
        reasons.append('TELEMETRY_LOST')
    if ctx.get('movement_permission') is not True:
        reasons.append('MOVEMENT_PERMISSION')
    if ctx.get('heartbeat_fresh') is not True:
        reasons.append('STALE_HEARTBEAT')
    if ctx.get('lease_fresh') is not True:
        reasons.append('LEASE_STALE')
    if ctx.get('fault') is True or ctx.get('fault') is None:
        reasons.append('FAULT_OR_UNKNOWN')
    if ctx.get('brake_apply_command') is not True:
        reasons.append('BRAKE_APPLY_COMMAND_ABSENT')
    if ctx.get('physical_cd_isolated') is not True:
        reasons.append('CD_ISOLATION_UNCONFIRMED')
    if ctx.get('steering') not in (None, 0, 0.0):
        reasons.append('TURN_FORBIDDEN')
    direction = ctx.get('direction')
    if direction not in (None, *ALLOWED_DIRECTIONS):
        reasons.append('TURN_FORBIDDEN')
    if direction == 'REVERSE' and ctx.get('stop_confirmed') is not True:
        reasons.append('WAIT_STOP_BEFORE_REVERSAL')
    if ctx.get('auto_resume') is True:
        reasons.append('AUTO_RESUME_FORBIDDEN')
    if ctx.get('previous_cutoff') is True and ctx.get('explicit_reset') is not True:
        reasons.append('NO_AUTOMATIC_RESUME')

    duty_in = ctx.get('duty', 0.0)
    duty = _cap_duty(duty_in)
    if _finite(duty_in) and abs(float(duty_in)) > DUTY_LIMIT + 1e-12:
        reasons.append('DUTY_LIMIT')
        duty = 0.0
    if not _finite(duty_in) and duty_in not in (None,):
        reasons.append('DUTY_NOT_FINITE')
        duty = 0.0

    cutoff = bool(reasons)
    if cutoff:
        duty = 0.0

    request_hold = True if cutoff or ctx.get('mode') != HOLD_MODE else False
    request_disarm = True if cutoff or ctx.get('disarmed') is not True else False
    if ctx.get('mode') == MANUAL_MODE:
        reasons.append('NATIVE_MANUAL_THROTTLE_PATH')
        cutoff = True
        duty = 0.0
        request_hold = True
        request_disarm = True

    left = 0.0 if cutoff else duty
    right = 0.0 if cutoff else duty
    return CutoffDecision(
        cutoff=cutoff,
        reasons=reasons,
        duty=duty,
        left_vesc_duty=left,
        right_vesc_duty=right,
        milliduty=int(round(duty * 10000)),
        steering=0.0,
        request_hold=request_hold,
        request_disarm=request_disarm,
        request_brake_apply=True,
        auto_resume=False,
        live_motion='BLOCKED',
        native_manual_intercept='HOLD_AND_DISARM',
        lua_manual_throttle_override=False,
        mot_thr_max_is_vesc_limit=False,
        duty_limit=DUTY_LIMIT,
        physical_hardware_cutoff='CD_ISOLATION_UNTIL_LIVE_CHECK',
    )
