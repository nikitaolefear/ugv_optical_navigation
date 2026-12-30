"""HOME → 2 m forward → confirmed stop → HOME.

Uses LinearMotionController and GatedLinearMotion. Publishes milliduty on
OwnerTractionTransport. A duty log without a wire write is not real output.
Reverse is allowed only after stop_confirmed. STOP latches with no auto-resume.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_LINEAR = _ROOT / 'DAY 34' / 'patches' / 'linear-motion'
_PREP = _ROOT / 'DAY 34' / 'prep'
_HERE = Path(__file__).resolve().parent
for path in (_LINEAR, _PREP, str(_HERE)):
    text = str(path)
    if text not in sys.path:
        sys.path.insert(0, text)

from linear_controller import (  # noqa: E402
    STOP_SPEED_M_S,
    Direction,
    LinearMotionController,
    MotionCommand,
    Phase,
    PoseSample,
    VESC_DUTY_LIMIT,
)
from motion_gate import GatedLinearMotion, LockSnapshot  # noqa: E402
from owner_traction_transport import (  # noqa: E402
    OwnerTractionTransport,
    TractionRefused,
    evaluate_gates,
    milliduty,
)

ROUTE = [0.0, 2.0, 0.0]
TARGET_M = 2.0
TIMEOUT_S = 180.0


class LinearTractionMission:
    def __init__(self, transport=None):
        if VESC_DUTY_LIMIT != 0.02:
            raise TractionRefused('DUTY_LIMIT_CHANGED')
        self.controller = LinearMotionController()
        self.controller.set_waypoints(ROUTE, cyclic=False)
        if list(self.controller.waypoints) != [0.0, TARGET_M, 0.0]:
            raise TractionRefused('ROUTE')
        if self.controller.duty_limit != 0.02:
            raise TractionRefused('DUTY_LIMIT_CHANGED')
        self.gate = GatedLinearMotion(self.controller)
        self.transport = transport or OwnerTractionTransport()
        self.stop_confirmed = False
        self.stop_latched = False
        self.terminal = False
        self.started = False
        self.paused = False
        self.reason = ''
        self.phase = 'idle'
        self.last_view: dict = {}
        self.last_publish: dict = {}
        self._reverse_admitted = False

    def start(self) -> None:
        if self.stop_latched or self.transport.stop_latched:
            raise TractionRefused('STOP')
        if self.paused:
            raise TractionRefused('PAUSED')
        if self.terminal:
            raise TractionRefused('NO_AUTOMATIC_RESUME')
        self.controller.set_waypoints(ROUTE, cyclic=False)
        self.controller.start()
        self.started = True
        self.phase = 'running'
        self.reason = ''

    def pause(self) -> None:
        if self.stop_latched or self.transport.stop_latched:
            raise TractionRefused('STOP')
        if self.terminal:
            raise TractionRefused('NO_AUTOMATIC_RESUME')
        self.paused = True
        self.started = False
        self.phase = 'paused'
        self.reason = 'OPERATOR_PAUSE'
        self._reverse_admitted = False

    def resume(self) -> None:
        if self.stop_latched or self.transport.stop_latched:
            raise TractionRefused('STOP')
        if self.terminal:
            raise TractionRefused('NO_AUTOMATIC_RESUME')
        if not self.paused:
            raise TractionRefused('RESUME_NOT_PAUSED')
        if not self.stop_confirmed:
            raise TractionRefused('WAIT_STOP_BEFORE_REVERSAL')
        self.paused = False
        self.started = True
        self.phase = 'running'
        self.reason = ''
        if self.controller.phase is Phase.IDLE:
            self.controller.start()

    def rearm_after_complete(self) -> None:
        if self.stop_latched or self.transport.stop_latched:
            raise TractionRefused('STOP')
        if self.reason != 'MISSION_COMPLETE' and self.phase != 'complete':
            raise TractionRefused('NOT_COMPLETE')
        self.controller.set_waypoints(ROUTE, cyclic=False)
        self.terminal = False
        self.started = False
        self.paused = False
        self.reason = ''
        self.phase = 'idle'
        self.stop_confirmed = False
        self._reverse_admitted = False

    def stop(self) -> None:
        self.stop_latched = True
        self.transport.latch_stop()
        self.controller.stop()
        self.terminal = True
        self.paused = False
        self.reason = 'STOP'
        self.phase = 'stopped'
        self.stop_confirmed = False
        self._reverse_admitted = False

    def reset(self) -> None:
        raise TractionRefused('STOP_RESET_FORBIDDEN')

    def tick(self, pose: PoseSample, locks: LockSnapshot, ctx: dict, fd) -> dict:
        ctx = dict(ctx or {})
        if self.terminal:
            zero = _hold_command(pose, self.reason or 'NO_AUTOMATIC_RESUME')
            return self._publish(0.0, zero, ctx, fd, extra_blocks=[self.reason or 'NO_AUTOMATIC_RESUME'],
                                 phase='stopped')
        if self.stop_latched or locks.stop_latch or ctx.get('stop') is not False:
            return self._halt('STOP', pose, ctx, fd)
        elapsed = ctx.get('elapsed_s')
        if isinstance(elapsed, (int, float)) and math.isfinite(elapsed) and elapsed > TIMEOUT_S:
            return self._halt('TIMEOUT', pose, ctx, fd)
        if not pose.fresh or not math.isfinite(pose.s_m):
            return self._halt('STALE_OPTICAL_POSE', pose, ctx, fd)
        speed_known = math.isfinite(pose.speed_m_s)
        if self.paused:
            if speed_known and abs(pose.speed_m_s) <= STOP_SPEED_M_S:
                self.stop_confirmed = True
            else:
                self.stop_confirmed = False
            zero = _hold_command(pose, 'OPERATOR_PAUSE')
            view = self._publish(0.0, zero, ctx, fd, extra_blocks=['OPERATOR_PAUSE'], phase='paused')
            view['reason'] = 'OPERATOR_PAUSE'
            view['auto_resume'] = False
            return view
        blocks = evaluate_gates(ctx)
        if blocks:
            return self._halt(blocks[0], pose, ctx, fd)
        if not speed_known:
            self.stop_confirmed = False
            zero = _hold_command(pose, 'SPEED_UNCONFIRMED')
            return self._publish(0.0, zero, ctx, fd, extra_blocks=['SPEED_UNCONFIRMED'], phase='wait_speed')
        if not self.started:
            self.start()
        command = self.gate.tick(pose, locks)
        if command.note.startswith('GATED:'):
            return self._publish(0.0, command, ctx, fd, extra_blocks=[command.note], phase='gated')
        if abs(command.duty) > VESC_DUTY_LIMIT + 1e-12:
            return self._halt('DUTY_LIMIT', pose, ctx, fd)
        if command.note == 'STOP_LATCH':
            return self._halt('STOP', pose, ctx, fd)
        if abs(pose.speed_m_s) <= STOP_SPEED_M_S:
            self.stop_confirmed = True
        else:
            self.stop_confirmed = False
        reverse = command.direction is Direction.REVERSE or command.duty < 0
        if reverse and not self.stop_confirmed and not self._reverse_admitted:
            ctx = dict(ctx, direction='REVERSE', stop_confirmed=False)
            published = self._publish(
                0.0, command, ctx, fd,
                extra_blocks=['WAIT_STOP_BEFORE_REVERSAL'],
                phase='wait_stop',
            )
            published['stop_confirmed'] = False
            return published
        if reverse:
            self._reverse_admitted = True
            ctx = dict(ctx, direction='REVERSE', stop_confirmed=True)
            return self._publish(command.duty, command, ctx, fd, phase='reverse')
        self._reverse_admitted = False
        if command.note == 'MISSION_COMPLETE' or (
                command.phase is Phase.HOLDING and command.goal_reached):
            view = self._publish(0.0, command, ctx, fd, phase='complete')
            self.terminal = True
            self.paused = False
            self.reason = 'MISSION_COMPLETE'
            view['reason'] = 'MISSION_COMPLETE'
            view['auto_resume'] = False
            return view
        ctx = dict(ctx, direction='FORWARD', stop_confirmed=self.stop_confirmed)
        return self._publish(command.duty, command, ctx, fd, phase='forward')

    def _halt(self, reason, pose, ctx, fd) -> dict:
        self.terminal = True
        self.stop_latched = reason == 'STOP'
        if reason == 'STOP':
            self.transport.latch_stop()
            self.controller.stop()
        else:
            self.controller.stop()
        self.reason = reason
        self.phase = 'stopped'
        self.paused = False
        self.stop_confirmed = False
        self._reverse_admitted = False
        zero = _hold_command(pose, reason)
        ctx = dict(ctx, stop=False if reason != 'STOP' else True, direction='HOLD')
        view = self._publish(0.0, zero, ctx, fd, extra_blocks=[reason], phase='stopped')
        view['reason'] = reason
        view['auto_resume'] = False
        return view

    def _publish(self, duty, command, ctx, fd, *, extra_blocks=None, phase=None) -> dict:
        milliduty(duty)
        published = self.transport.publish(fd, duty, ctx)
        if extra_blocks:
            blocks = list(published['blocks'])
            for code in extra_blocks:
                if code not in blocks:
                    blocks.append(code)
            published = dict(published, blocks=blocks, reason=blocks[0] if blocks else published['reason'])
        if phase:
            self.phase = phase
        view = {
            'duty': published['duty'],
            'milliduty': published['milliduty'],
            'written': published['written'],
            'bytes': published['bytes'],
            'mock': False,
            'real_hardware': bool(published['written'] and published['milliduty'] != 0
                                  and not published['blocks']),
            'direction': command.direction.value if command.direction else 'HOLD',
            'note': command.note,
            'phase': self.phase,
            'reason': published['reason'] or self.reason,
            'blocks': list(published['blocks']),
            'waypoints': list(ROUTE),
            'stop_confirmed': self.stop_confirmed,
            'stop_latched': self.stop_latched or self.transport.stop_latched,
            'auto_resume': False,
            'steering': 0.0,
            'source': 'AUTO',
            'wire_name': published['wire_name'],
            'packet': published.get('packet'),
        }
        self.last_view = view
        self.last_publish = published
        return view


def _hold_command(pose: PoseSample, reason: str) -> MotionCommand:
    return MotionCommand(
        duty=0.0,
        direction=Direction.HOLD,
        remaining_m=0.0,
        target_s_m=None,
        waypoint_index=0,
        waypoints=list(ROUTE),
        phase=Phase.STOPPED,
        progress_pct=0.0,
        goal_reached=False,
        cyclic=False,
        real_hardware=False,
        note=reason,
    )


def unlocked_locks() -> LockSnapshot:
    """Locks that GatedLinearMotion already accepts. Does not ARM or RELEASE."""
    return LockSnapshot(
        stop_latch=False,
        movement_allowed=True,
        tx_enabled=False,
        armed=False,
        release_active=False,
        hardware_repair_confirmed=True,
    )


def admitted_ctx(**extra) -> dict:
    ctx = {
        'stop': False,
        'cutoff_active': False,
        'owner_fresh': True,
        'rc_fresh': True,
        'heartbeat_fresh': True,
        'pose_fresh': True,
        'movement_permission': True,
        'inhibit': False,
        'fault': False,
        'telemetry_fresh': True,
        'brake_physical': 'RELEASED',
        'brake_observation': 'OPERATOR_PHYSICAL',
        'steering': 0,
        'elapsed_s': 1.0,
        'now_s': 1.0,
        'direction': 'FORWARD',
        'stop_confirmed': False,
    }
    ctx.update(extra)
    return ctx
