"""First 2 m forward run, offline only.

Uses the existing MissionBackend, its MockMotionSink, and one
LinearMotionController. It does not open a port, does not construct a second
Owner, and does not write the Owner file descriptor. No production traction
message exists on that link, so a passing gate still publishes nothing.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(_ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from linear_controller import (  # noqa: E402
    Direction,
    PoseSample,
    VESC_DUTY_LIMIT,
)
from mission_backend import MissionBackend, MissionRejected  # noqa: E402

TARGET_M = 2.0
# Wall-clock bound. It is not a speed and it does not interpret duty as velocity.
TIMEOUT_S = 180.0
TRANSPORT_BLOCK = 'NO_PRODUCTION_TRACTION_TRANSPORT'

_LABELS = {
    'MISSING_ADMISSION': 'немає допуску оператора',
    'DEPLOYMENT_NOT_ACCEPTED': 'немає прийнятого розгортання',
    'INVALID_MODE': 'режим не є MANUAL',
    'ARMED_STATE_NOT_CONFIRMED': 'стан DISARMED не підтверджено',
    'STALE_HEARTBEAT': 'HEARTBEAT застарілий',
    'STALE_OPTICAL_POSE': 'оптична поза застаріла',
    'UNVERIFIED_ALIGNMENT': 'оптичне вирівнювання не підтверджене',
    'INVALID_BRAKE_STATE': 'стан гальм недійсний',
    'BRAKE_READINESS': 'готовність гальм не підтверджена',
    'STOP': 'STOP',
    'MOVEMENT_PERMISSION': 'немає дозволу на рух',
    'INHIBIT': 'inhibit',
    'FAULT': 'несправність',
    'REVERSE_BLOCKED': 'реверс заблоковано',
    'TIMEOUT': 'таймаут',
    'REAL_OUTPUT_REFUSED': 'реальний вихід заборонено',
    TRANSPORT_BLOCK: 'немає production transport',
}


class ProductionMotionAdapter:
    def __init__(self, owner):
        if owner is None:
            raise MissionRejected('Owner is required')
        if getattr(owner, 'motion_adapter', None) is not None:
            raise MissionRejected('Owner already has the motion adapter')
        if VESC_DUTY_LIMIT != 0.02:
            raise MissionRejected('VESC ±2% limit was changed')
        backend = getattr(owner, 'mission_backend', None)
        if backend is None:
            backend = MissionBackend()
            backend.attach_owner(owner)
        elif getattr(owner, 'mission_backend', None) is not backend:
            raise MissionRejected('Refusing a second MissionBackend')
        self.owner = owner
        self.backend = backend
        self.sink = backend.sink
        self.controller = backend.controller
        if self.controller.duty_limit != 0.02:
            raise MissionRejected('Controller duty limit is not ±2%')
        if self.controller.waypoints:
            self._require_route()
        else:
            self.controller.set_waypoints([TARGET_M], cyclic=False)
        self.stop_confirmed = False
        self.real_output_enabled = False
        self.terminal = False
        self.started = False
        self.reason = ''
        self.blocks: list[str] = []
        self.phase = 'idle'
        self.traveled_m = None
        self.brake_physical = 'UNKNOWN'
        self.result = 'Завершення не підтверджено'
        self.published_bytes = 0
        owner.motion_adapter = self

    def enable_real_output(self):
        self.real_output_enabled = False
        raise MissionRejected('Production traction output blocked')

    def publish(self, fd, duty):
        """Refuse the Owner link. fd.write is never called."""
        del fd, duty
        self.published_bytes = 0
        return {
            'written': False,
            'bytes': 0,
            'reason': TRANSPORT_BLOCK,
            'real_output_enabled': False,
        }

    def step(self, ctx):
        if not isinstance(ctx, dict):
            ctx = {}
        if self.terminal:
            self.sink.zero()
            self.phase = 'stopped'
            self.blocks = ['NO_AUTOMATIC_RESUME']
            return self.view()
        elapsed = _finite(ctx.get('elapsed_s'))
        if elapsed is not None and elapsed > TIMEOUT_S:
            return self._close('TIMEOUT')
        self.blocks = _blocks(ctx)
        safety = [code for code in self.blocks if code != TRANSPORT_BLOCK]
        self._remember_distance(ctx)
        if 'STOP' in safety or ctx.get('stop') is not False:
            return self._close('STOP')
        if 'STALE_HEARTBEAT' in safety:
            return self._close('STALE_HEARTBEAT')
        if 'STALE_OPTICAL_POSE' in safety:
            return self._close('STALE_OPTICAL_POSE')
        if 'UNVERIFIED_ALIGNMENT' in safety:
            return self._close('UNVERIFIED_ALIGNMENT')
        if 'FAULT' in safety:
            return self._close('FAULT')
        if 'INHIBIT' in safety:
            return self._close('INHIBIT')
        if 'INVALID_BRAKE_STATE' in safety:
            return self._close('INVALID_BRAKE_STATE')
        if not _brake_ready(ctx):
            return self._close('BRAKE_READINESS')
        if 'MOVEMENT_PERMISSION' in safety:
            return self._close('MOVEMENT_PERMISSION')
        if 'MISSING_ADMISSION' in safety:
            return self._close('MISSING_ADMISSION')
        if ctx.get('stop_confirmed') is True and self.sink.duty == 0.0:
            self.stop_confirmed = True
        requested = _finite(ctx.get('requested_duty'))
        reverse = ctx.get('direction') == 'REVERSE' or (requested is not None and requested < 0)
        if reverse and not self.stop_confirmed:
            self.sink.zero()
            self.blocks = ['REVERSE_BLOCKED']
            self.reason = 'REVERSE_BLOCKED'
            self.phase = 'blocked'
            self.publish(ctx.get('fd'), 0.0)
            return self.view()
        if safety and not reverse:
            self.sink.zero()
            self.phase = 'blocked'
            self.publish(ctx.get('fd'), 0.0)
            return self.view()
        distance = self.traveled_m
        if distance is None:
            return self._close('STALE_OPTICAL_POSE')
        if distance >= TARGET_M - 0.05:
            proof = ctx.get('brake_physical') if _physical_brake(ctx) else None
            return self._close('TARGET', proof)
        if not self.started:
            self.controller.start()
            self.started = True
        command = self.controller.tick(PoseSample(distance, 0.0, 0.0, True))
        if reverse:
            duty = requested if requested is not None else -min(abs(command.duty), VESC_DUTY_LIMIT)
            if duty >= 0 or duty < -VESC_DUTY_LIMIT - 1e-12:
                return self._close('FAULT')
            self.sink.write(duty)
            self.publish(ctx.get('fd'), duty)
            self.phase = 'reverse'
            self.reason = ''
            self.stop_confirmed = False
            return self.view()
        if command.direction is Direction.REVERSE or command.duty < 0:
            self.sink.zero()
            self.blocks = ['REVERSE_BLOCKED']
            self.reason = 'REVERSE_BLOCKED'
            self.phase = 'blocked'
            self.publish(ctx.get('fd'), 0.0)
            return self.view()
        if command.duty > VESC_DUTY_LIMIT + 1e-12:
            return self._close('FAULT')
        self.sink.write(command.duty)
        self.publish(ctx.get('fd'), command.duty)
        self.phase = 'forward'
        self.reason = ''
        self.stop_confirmed = False
        if ctx.get('stop_confirmed') is True and self.sink.duty == 0.0:
            self.stop_confirmed = True
        return self.view()

    def view(self):
        return {
            'real_output_enabled': False,
            'target_m': TARGET_M,
            'traveled_m': self.traveled_m,
            'phase': self.phase,
            'blocks': list(self.blocks),
            'reason': self.reason,
            'brake_physical': self.brake_physical,
            'result': self.result,
            'auto_resume': False,
            'published_bytes': self.published_bytes,
            'sink_duty': self.sink.duty,
        }

    def _close(self, reason, brake_physical=None):
        self.terminal = True
        self.reason = reason
        self.blocks = [reason]
        self.phase = 'complete' if reason == 'TARGET' else 'stopped'
        self.sink.zero()
        self.stop_confirmed = False
        if self.started or self.controller.phase.value != 'IDLE':
            self.controller.stop()
        self.publish(None, 0.0)
        if brake_physical == 'APPLIED':
            self.brake_physical = 'APPLIED'
            self.result = 'Ціль досягнута. Фізична зупинка підтверджена окремим спостереженням.'
        elif reason == 'TARGET':
            self.brake_physical = 'UNKNOWN'
            self.result = 'Ціль досягнута. Фізична зупинка не підтверджена.'
        elif reason == 'TIMEOUT':
            self.result = 'Таймаут. Рух не продовжується.'
        elif reason == 'STOP':
            self.result = 'STOP. Рух не продовжується.'
        else:
            self.result = 'Зупинено. Рух не продовжується.'
        return self.view()

    def _require_route(self):
        if list(self.controller.waypoints) != [TARGET_M] or self.controller.cyclic:
            raise MissionRejected('Existing route is incompatible with the 2 m mission')

    def _remember_distance(self, ctx):
        if ctx.get('pose_fresh') is not True:
            return
        distance = _finite(ctx.get('s_m'))
        if distance is None or distance < -0.05 or distance > TARGET_M + 0.5:
            return
        self.traveled_m = distance


def panel_lines(status, adapter):
    """Operator text. Distances only. No X, Y, or yaw."""
    status = status if isinstance(status, dict) else {}
    view = adapter.view() if adapter is not None and hasattr(adapter, 'view') else None
    traveled = None if view is None else view.get('traveled_m')
    if traveled is None:
        traveled = status.get('along_m')
    if isinstance(traveled, (int, float)) and math.isfinite(float(traveled)):
        traveled_text = f'Пройдена дистанція: {float(traveled):.2f} м'
    else:
        traveled_text = 'Пройдена дистанція: невідома'
    if view is None:
        blocks = 'Блокування: реальний вихід заблоковано; немає production transport'
        motion = 'Стан руху: вихід заблоковано'
        result = 'Завершення не підтверджено'
        stop = 'STOP: утримано' if status.get('reason') == 'STOP' else 'STOP: очікує штатного стану'
        brake = 'Стан гальм: UNKNOWN'
    else:
        names = [_LABELS.get(code, code) for code in view['blocks']]
        blocks = 'Блокування: ' + ('; '.join(names) if names else 'немає')
        motion = {
            'forward': 'Стан руху: вперед, лише mock',
            'blocked': 'Стан руху: заблоковано',
            'stopped': 'Стан руху: зупинено',
            'complete': 'Стан руху: ціль досягнута',
        }.get(view['phase'], 'Стан руху: очікування')
        result = view['result']
        stop = 'STOP: спрацював' if 'STOP' in view['blocks'] or view['reason'] == 'STOP' else 'STOP: не спрацював'
        brake = f"Стан гальм: {view['brake_physical']}"
    return {
        'target_distance': 'Цільова дистанція: 2.0 м',
        'traveled_distance': traveled_text,
        'motion_state': motion,
        'block_reasons': blocks,
        'stop_state': stop,
        'run_result': result,
        'brake_line': brake,
        'real_output_line': 'Реальний вихід: заблоковано',
    }


def _blocks(ctx):
    reasons = []
    if ctx.get('operator_admission') is not True:
        reasons.append('MISSING_ADMISSION')
    if ctx.get('deployment_accepted') is not True:
        reasons.append('DEPLOYMENT_NOT_ACCEPTED')
    if ctx.get('operating_mode') != 'MANUAL':
        reasons.append('INVALID_MODE')
    if ctx.get('armed') is not False:
        reasons.append('ARMED_STATE_NOT_CONFIRMED')
    if ctx.get('heartbeat_fresh') is not True:
        reasons.append('STALE_HEARTBEAT')
    if ctx.get('pose_fresh') is not True:
        reasons.append('STALE_OPTICAL_POSE')
    if ctx.get('alignment_verified') is not True:
        reasons.append('UNVERIFIED_ALIGNMENT')
    if ctx.get('brake_state') != 'VALID':
        reasons.append('INVALID_BRAKE_STATE')
    if ctx.get('stop') is not False:
        reasons.append('STOP')
    if ctx.get('movement_permission') is not True:
        reasons.append('MOVEMENT_PERMISSION')
    if ctx.get('inhibit') is not False:
        reasons.append('INHIBIT')
    if ctx.get('fault') is True:
        reasons.append('FAULT')
    if ctx.get('direction') not in (None, 'FORWARD'):
        reasons.append('REVERSE_BLOCKED')
    reasons.append(TRANSPORT_BLOCK)
    return reasons


def _brake_ready(ctx):
    """UNKNOWN, PWM, and ACK are not brake readiness."""
    if ctx.get('brake_physical') in (None, '', 'UNKNOWN'):
        return False
    if ctx.get('brake_observation') != 'OPERATOR_PHYSICAL':
        return False
    if ctx.get('pwm_is_proof') is True or ctx.get('ack_is_proof') is True:
        return False
    return ctx.get('brake_physical') in ('READY', 'APPLIED')


def _physical_brake(ctx):
    """PWM and ACK are not a brake position."""
    if ctx.get('brake_physical') != 'APPLIED':
        return False
    if ctx.get('brake_observation') != 'OPERATOR_PHYSICAL':
        return False
    if ctx.get('pwm_is_proof') is True or ctx.get('ack_is_proof') is True:
        return False
    return True


def _finite(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def admitted_forward(**extra):
    """Offline context with every gate present. It still cannot publish."""
    ctx = {
        'operator_admission': True,
        'deployment_accepted': True,
        'operating_mode': 'MANUAL',
        'armed': False,
        'heartbeat_fresh': True,
        'pose_fresh': True,
        'alignment_verified': True,
        'brake_state': 'VALID',
        'brake_physical': 'READY',
        'brake_observation': 'OPERATOR_PHYSICAL',
        'stop': False,
        'movement_permission': True,
        'inhibit': False,
        'fault': False,
        'direction': 'FORWARD',
        's_m': 0.2,
        'elapsed_s': 1.0,
        'fd': None,
    }
    ctx.update(extra)
    return ctx
