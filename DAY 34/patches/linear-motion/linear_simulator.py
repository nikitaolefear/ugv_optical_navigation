"""DEMO linear mission runner on top of LinearMotionController.

Extends the deploy_snapshot Simulator idea: server-side state, START/STOP,
FORWARD/REVERSE without yaw flip, mock pose only. Never arms Pixhawk or
enables ExternalNav TX / VESC.
"""
from __future__ import annotations

import math
import threading
import time
from copy import deepcopy
from typing import Sequence

try:
    from .linear_controller import (
        Direction,
        LinearMotionController,
        MotionCommand,
        Phase,
        PoseSample,
        VESC_DUTY_LIMIT,
        parse_waypoint_text,
    )
except ImportError:  # script / unittest path
    from linear_controller import (
        Direction,
        LinearMotionController,
        MotionCommand,
        Phase,
        PoseSample,
        VESC_DUTY_LIMIT,
        parse_waypoint_text,
    )


class TransitionError(ValueError):
    pass


class LinearSimulator:
    """Mock plant: duty → along-track speed → integrated `s`."""

    MAX_SPEED_M_S = 0.5  # visual DEMO speed at full allowed duty
    YAW_RAD = 0.0        # platform heading fixed; reverse does not rotate

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.RLock()
        self.controller = LinearMotionController()
        self.state = 'READY'
        self.revision = 0
        self.last = clock()
        self.s_m = 0.0
        self.speed_m_s = 0.0
        self.yaw_rad = self.YAW_RAD
        self.last_cmd = MotionCommand(
            duty=0.0, direction=Direction.HOLD, remaining_m=0.0, target_s_m=None,
            waypoint_index=0, waypoints=[], phase=Phase.IDLE, progress_pct=0.0,
            goal_reached=False, cyclic=False,
        )
        self.events: list[dict] = []
        self.requests: dict = {}
        self.waypoint_text = '0, 10'
        self.cyclic = False
        self.controller.set_waypoints([0.0, 10.0], cyclic=False)
        self.mission_observer = None
        self._log('Лінійний симулятор готовий. Реальних команд руху немає.')

    def track_missions(self, observer) -> None:
        """Optional accounting hook (compatible with deploy_snapshot HMI)."""
        self.mission_observer = observer

    def _log(self, message: str) -> None:
        self.events.append({'number': self.revision, 'message': message})
        self.events = self.events[-100:]

    def _pose(self) -> PoseSample:
        return PoseSample(s_m=self.s_m, yaw_rad=self.yaw_rad,
                          speed_m_s=self.speed_m_s, fresh=True)

    def _integrate(self, duty: float, dt: float) -> None:
        # Map capped duty to mock speed; sign is body-forward.
        self.speed_m_s = (duty / VESC_DUTY_LIMIT) * self.MAX_SPEED_M_S if VESC_DUTY_LIMIT else 0.0
        # Body forward aligned with +s at yaw=0.
        self.s_m += self.speed_m_s * math.cos(self.yaw_rad) * dt

    def _tick(self) -> None:
        now = self.clock()
        dt = now - self.last
        self.last = now
        if not math.isfinite(dt) or dt < 0:
            self.state = 'FAULT'
            self.revision += 1
            self._log('Помилка годинника симулятора.')
            return
        if self.state == 'MOVING':
            cmd = self.controller.tick(self._pose())
            self.last_cmd = cmd
            self._integrate(cmd.duty, min(dt, 0.25))
            # Re-evaluate after motion for arrival.
            cmd = self.controller.tick(self._pose())
            self.last_cmd = cmd
            if cmd.phase is Phase.HOLDING and cmd.goal_reached and not cmd.cyclic:
                self.state = 'COMPLETE'
                self.speed_m_s = 0.0
                self.revision += 1
                self._log('Цільову послідовність досягнуто (симуляція).')
            elif cmd.phase is Phase.FAULT:
                self.state = 'FAULT'
                self.speed_m_s = 0.0
                self.revision += 1
                self._log('FAULT: втрата позиції.')
            elif cmd.note == 'LEG_COMPLETE_CYCLIC':
                self._log('Цикл: нога завершена, зупинка перед зміною напрямку.')

    def _snapshot(self) -> dict:
        cmd = self.last_cmd
        return dict(
            mode='SIMULATION',
            real_hardware=False,
            movement_allowed=False,
            externalnav_tx=False,
            vesc_duty_limit=VESC_DUTY_LIMIT,
            state=self.state,
            revision=self.revision,
            position_m=round(self.s_m, 3),
            target_position_m=None if cmd.target_s_m is None else round(cmd.target_s_m, 3),
            remaining_m=cmd.remaining_m,
            direction=cmd.direction.value,
            progress=cmd.progress_pct,
            goal_reached=cmd.goal_reached,
            phase=cmd.phase.value,
            duty_cmd=round(cmd.duty, 5),
            speed_m_s=round(self.speed_m_s, 3),
            heading_deg=round(math.degrees(self.yaw_rad), 1),
            waypoints=list(cmd.waypoints),
            waypoint_index=cmd.waypoint_index,
            waypoint_text=self.waypoint_text,
            cyclic=self.cyclic,
            note=cmd.note,
            pixhawk='UNAVAILABLE',
            vision='MOCK_ALONG_TRACK',
            armed=None,
            events=deepcopy(self.events),
        )

    def snapshot(self) -> dict:
        with self.lock:
            self._tick()
            return self._snapshot()

    def configure(self, waypoints: Sequence[float] | str, *, cyclic: bool = False) -> dict:
        with self.lock:
            if self.state == 'MOVING':
                raise TransitionError('Зміна маршруту лише після STOP/RESET.')
            points = parse_waypoint_text(waypoints) if isinstance(waypoints, str) else [float(x) for x in waypoints]
            self.waypoint_text = ', '.join(str(p) for p in points)
            self.cyclic = bool(cyclic)
            self.controller.set_waypoints(points, cyclic=self.cyclic)
            self.revision += 1
            self._log(f'Маршрут: {self.waypoint_text}' + (' (цикл)' if self.cyclic else ''))
            self.last_cmd = self.controller.tick(self._pose())
            return self._snapshot()

    def command(self, body: dict, *, actor=None) -> dict:
        with self.lock:
            self._tick()
            action = body.get('action')
            request_id = body.get('request_id')
            if not isinstance(request_id, str) or not 1 <= len(request_id) <= 100:
                raise TransitionError('Потрібен request_id (1–100 символів).')
            if request_id in self.requests:
                if self.requests[request_id] != body:
                    raise TransitionError('request_id вже використано для іншої команди.')
                return self._snapshot()
            if action not in ('stop', 'hold', 'fault', 'estop') and (
                    type(body.get('revision')) is not int or body['revision'] != self.revision):
                raise TransitionError('Стан змінився. Оновіть дані та повторіть дію.')

            if action == 'configure':
                if self.state not in ('READY', 'STOPPED', 'COMPLETE', 'HOLD'):
                    raise TransitionError('configure лише у READY/STOPPED/COMPLETE/HOLD.')
                pts = body.get('waypoints')
                if isinstance(pts, str):
                    points = parse_waypoint_text(pts)
                elif isinstance(pts, list):
                    points = [float(x) for x in pts]
                else:
                    raise TransitionError('waypoints: список або рядок')
                self.waypoint_text = ', '.join(str(p) for p in points)
                self.cyclic = bool(body.get('cyclic', False))
                self.controller.set_waypoints(points, cyclic=self.cyclic)
                message = f'Маршрут збережено: {self.waypoint_text}'
            elif action == 'start':
                if self.state not in ('READY', 'COMPLETE') or body.get('confirmed') is not True:
                    raise TransitionError('START потребує READY/COMPLETE та confirmed=true.')
                if not self.controller.waypoints:
                    raise TransitionError('Немає точок маршруту.')
                self.controller.start()
                self.state = 'MOVING'
                message = 'START: симульований лінійний рух (FORWARD/REVERSE).'
            elif action == 'stop':
                self.controller.stop()
                self.speed_m_s = 0.0
                if self.state not in ('FAULT', 'E_STOP'):
                    self.state = 'STOPPED'
                message = 'STOP: місію скасовано. Потрібен RESET.'
            elif action == 'hold':
                self.speed_m_s = 0.0
                self.controller.direction = Direction.HOLD
                if self.state not in ('FAULT', 'E_STOP', 'STOPPED'):
                    self.state = 'HOLD'
                message = 'HOLD: симулятор зупинено.'
            elif action == 'estop':
                self.controller.stop()
                self.speed_m_s = 0.0
                self.state = 'E_STOP'
                message = 'E-STOP симулятора.'
            elif action == 'reset':
                self.controller.reset()
                # Keep physical mock pose; re-arm IDLE for new START.
                self.speed_m_s = 0.0
                self.state = 'READY'
                if self.controller.waypoints:
                    self.controller.set_waypoints(self.controller.waypoints, cyclic=self.cyclic)
                message = 'RESET: готовий до нового START (поза без примусового 0).'
            elif action == 'set_pose':
                # Test/demo only: inject along-track coordinate.
                if type(body.get('s_m')) not in (int, float) or not math.isfinite(body['s_m']):
                    raise TransitionError('set_pose потребує скінченне s_m.')
                self.s_m = float(body['s_m'])
                self.speed_m_s = 0.0
                message = f'Мітка позиції s={self.s_m:.3f} м (mock).'
            elif action == 'fault':
                if self.state != 'E_STOP':
                    self.state = 'FAULT'
                self.speed_m_s = 0.0
                message = 'Імітація FAULT.'
            else:
                raise TransitionError('Невідома команда.')

            self.revision += 1
            self._log(message)
            self.requests[request_id] = deepcopy(body)
            if len(self.requests) > 256:
                # drop oldest
                oldest = next(iter(self.requests))
                self.requests.pop(oldest)
            self.last_cmd = self.controller.tick(self._pose())
            return self._snapshot()
