"""Existing mechanical brakes without position sensors.

PWM, ACK, timers, and software variables are not physical proof. A one-shot
operator look is not continuous physical control. Without independent L/R
sensors, motion and unsupervised RELEASE stay BLOCKED.

Available: HOLD-APPLY with traction isolated, under direct operator watch.
"""
from __future__ import annotations

HARDWARE_BLOCKER = 'BRAKE_POSITION_SENSOR_ABSENT'
PROOF_REJECT = (
    'PWM_OR_ACK_NOT_PROOF',
    'TIMER_NOT_PROOF',
    'SOFTWARE_VARIABLE_NOT_PROOF',
    'MOCK_NOT_PROOF',
    HARDWARE_BLOCKER,
    'ONE_SHOT_OBSERVATION_NOT_CONTINUOUS',
    'STALE_OPERATOR_OBSERVATION',
)
# Freshness of the last operator look. This is not a mechanism timer and is
# not proof that the calipers stayed clamped after the look expired.
OBSERVATION_LEASE_S = 0.350
MODE_HOLD_APPLY_TRACTION_ISOLATED = 'HOLD_APPLY_TRACTION_ISOLATED'
MODE_SUPERVISED_MOTION = 'SUPERVISED_MOTION'
MODE_UNSUPERVISED_RELEASE = 'UNSUPERVISED_RELEASE'


def _false_proof(obs: dict) -> str | None:
    if obs.get('pwm_is_proof') is True or obs.get('ack_is_proof') is True:
        return 'PWM_OR_ACK_NOT_PROOF'
    if obs.get('timer_is_proof') is True or obs.get('elapsed_is_proof') is True:
        return 'TIMER_NOT_PROOF'
    if obs.get('software_is_proof') is True or obs.get('variable_is_proof') is True:
        return 'SOFTWARE_VARIABLE_NOT_PROOF'
    if obs.get('source') == 'MOCK' or obs.get('mock') is True:
        return 'MOCK_NOT_PROOF'
    return None


def observation_fresh(obs: dict, now: float, *, lease_s: float = OBSERVATION_LEASE_S) -> bool:
    confirmed_at = obs.get('confirmed_at')
    if not isinstance(confirmed_at, (int, float)):
        return False
    if now < confirmed_at:
        return False
    return (now - confirmed_at) <= lease_s


def left_right_applied(obs: dict) -> bool:
    left = obs.get('left')
    right = obs.get('right')
    return left == 'APPLIED' and right == 'APPLIED'


def evaluate(obs: dict | None, *, now: float, traction_isolated: bool,
             disarmed: bool = True, stop_latched: bool = True) -> dict:
    """Operator L/R sighting for existing hardware. Motion stays blocked."""
    obs = obs if isinstance(obs, dict) else {}
    reason = _false_proof(obs)
    if reason is not None:
        return _blocked(reason, obs, now)
    if obs.get('brake_observation') != 'OPERATOR_PHYSICAL':
        return _blocked(HARDWARE_BLOCKER, obs, now)
    if obs.get('left') not in ('APPLIED', 'RELEASED') or obs.get('right') not in ('APPLIED', 'RELEASED'):
        return _blocked(HARDWARE_BLOCKER, obs, now)
    if not observation_fresh(obs, now):
        return _blocked('STALE_OPERATOR_OBSERVATION', obs, now)
    if obs.get('continuous') is True and obs.get('sensor') is not True:
        return _blocked('ONE_SHOT_OBSERVATION_NOT_CONTINUOUS', obs, now)

    applied = left_right_applied(obs)
    hold_apply = (
        applied
        and traction_isolated is True
        and disarmed is True
        and stop_latched is True
    )
    return {
        'physical': 'APPLIED' if applied else 'UNKNOWN',
        'left': obs.get('left'),
        'right': obs.get('right'),
        'pwm_is_proof': False,
        'ack_is_proof': False,
        'timer_is_proof': False,
        'software_is_proof': False,
        'one_shot_is_continuous': False,
        'hardware_blocker': HARDWARE_BLOCKER,
        'observation_fresh': True,
        'motion_ok': False,
        'release_ok': False,
        'hold_apply_ok': hold_apply,
        'available_mode': MODE_HOLD_APPLY_TRACTION_ISOLATED if hold_apply else None,
        'blocked_modes': [MODE_SUPERVISED_MOTION, MODE_UNSUPERVISED_RELEASE],
        'reason': 'OPERATOR_SIGHTING_HOLD_APPLY' if hold_apply else 'OPERATOR_SIGHTING_NOT_HOLD_APPLY',
    }


def _blocked(reason: str, obs: dict, now: float) -> dict:
    return {
        'physical': 'UNKNOWN',
        'left': obs.get('left'),
        'right': obs.get('right'),
        'pwm_is_proof': False,
        'ack_is_proof': False,
        'timer_is_proof': False,
        'software_is_proof': False,
        'one_shot_is_continuous': False,
        'hardware_blocker': HARDWARE_BLOCKER,
        'observation_fresh': observation_fresh(obs, now) if isinstance(obs, dict) else False,
        'motion_ok': False,
        'release_ok': False,
        'hold_apply_ok': False,
        'available_mode': None,
        'blocked_modes': [MODE_SUPERVISED_MOTION, MODE_UNSUPERVISED_RELEASE],
        'reason': reason,
    }
