"""Brake/traction coordination on existing Owner safety interfaces.

PWM, ACK, mock sinks, and WEB MANUAL traction_ready()=False are not physical
RELEASE. GPIO17 is the front STOP bumper, not a brake-position sensor.

Hardware blocker: no independent left/right brake position feedback exists
in this project. Software will not invent that proof.
"""
from __future__ import annotations

HARDWARE_BLOCKER = 'BRAKE_POSITION_SENSOR_ABSENT'
PROOF_REJECT = ('PWM_OR_ACK_NOT_PROOF', 'MOCK_NOT_PROOF', HARDWARE_BLOCKER)


def _pwm_sample(diagnostics) -> dict:
    unknown = {'servo5_raw_us': None, 'servo6_raw_us': None, 'state': 'UNKNOWN'}
    if diagnostics is None:
        return unknown
    snapshot = None
    if hasattr(diagnostics, 'snapshot'):
        try:
            snapshot = diagnostics.snapshot()
        except (AttributeError, TypeError):
            snapshot = None
    raw = None
    if isinstance(snapshot, dict):
        raw = snapshot.get('brake_pwm')
    if raw is None and hasattr(diagnostics, 'servo_pwm'):
        raw = diagnostics.servo_pwm
    if not isinstance(raw, dict):
        return unknown
    return {
        'servo5_raw_us': raw.get('servo5_raw_us'),
        'servo6_raw_us': raw.get('servo6_raw_us'),
        'state': raw.get('servo_state') or raw.get('state') or 'UNKNOWN',
    }


class BrakeTractionCoordinator:
    def __init__(self, brake=None, diagnostics=None) -> None:
        self.brake = brake
        self.diagnostics = diagnostics
        self.last_apply = None
        self.hardware_blocker = HARDWARE_BLOCKER

    def hold_only(self) -> bool:
        brake = self.brake
        if brake is None:
            return True
        return getattr(brake, 'hold_only', True) is not False

    def web_traction_zero(self) -> bool:
        brake = self.brake
        if brake is None or not hasattr(brake, 'arbiter_state'):
            return True
        try:
            state = brake.arbiter_state(0)
        except TypeError:
            try:
                state = brake.arbiter_state()
            except Exception:
                return True
        except Exception:
            return True
        return not isinstance(state, dict) or state.get('traction') in (0, 0.0)

    def link_traction_ready(self) -> bool:
        brake = self.brake
        if brake is None or not hasattr(brake, 'traction_ready'):
            return False
        try:
            return brake.traction_ready() is True
        except Exception:
            return False

    def physical(self, observation: dict | None) -> dict:
        obs = observation if isinstance(observation, dict) else {}
        pwm = _pwm_sample(self.diagnostics)
        if obs.get('pwm_is_proof') is True or obs.get('ack_is_proof') is True:
            return self._unknown('PWM_OR_ACK_NOT_PROOF', pwm)
        if obs.get('source') == 'MOCK' or obs.get('mock') is True:
            return self._unknown('MOCK_NOT_PROOF', pwm)
        if obs.get('brake_observation') != 'OPERATOR_PHYSICAL':
            return self._unknown(HARDWARE_BLOCKER, pwm)
        reported = obs.get('brake_physical')
        if reported not in ('APPLIED', 'RELEASED', 'READY'):
            return self._unknown(HARDWARE_BLOCKER, pwm)
        return {
            'physical': reported,
            'reason': 'OPERATOR_PHYSICAL',
            'pwm': pwm,
            'pwm_is_proof': False,
            'ack_is_proof': False,
            'hardware_blocker': HARDWARE_BLOCKER,
            'motion_ok': reported in ('RELEASED', 'READY'),
        }

    def request_apply(self, reason: str) -> str:
        """STOP/fault path. Does not RELEASE."""
        self.last_apply = reason
        brake = self.brake
        if brake is not None and hasattr(brake, 'apply'):
            try:
                brake.apply()
            except Exception:
                return 'APPLY_REQUEST_FAILED'
        return 'APPLY_REQUESTED'

    def motion_blocks(self, observation: dict | None) -> list[str]:
        blocks = []
        if self.hold_only():
            blocks.append('HOLD_ONLY')
        if not self.web_traction_zero():
            blocks.append('WEB_TRACTION_NOT_ZERO')
        proof = self.physical(observation)
        if not proof['motion_ok']:
            blocks.append('BRAKE_UNCONFIRMED')
            if proof['reason'] in PROOF_REJECT:
                blocks.append(proof['reason'])
        return blocks

    def _unknown(self, reason: str, pwm: dict) -> dict:
        return {
            'physical': 'UNKNOWN',
            'reason': reason,
            'pwm': pwm,
            'pwm_is_proof': False,
            'ack_is_proof': False,
            'hardware_blocker': HARDWARE_BLOCKER,
            'motion_ok': False,
        }
