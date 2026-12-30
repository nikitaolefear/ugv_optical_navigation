"""Thin Owner IPC facade over ProductionTractionLoop and MissionOwner.

Does not open serial, ARM, RELEASE, or mix AUTO and UGVTRACTN1 in one START.
LIVE START is this IPC path. motion-admit.json is not a hidden START.
"""
from __future__ import annotations

import math
import os
import re

MOTION_OPERATIONS = (
    'MOTION_START',
    'MOTION_PAUSE',
    'MOTION_RESUME',
    'MOTION_STOP',
    'MOTION_STATUS',
)
STOP_SPEED_M_S = 0.02
LINEAR_PROFILE = 'linear_home_2m_home'
_ID = re.compile(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}')
_ACTOR = re.compile(r'[A-Za-z0-9_.-]{1,64}')


def finite_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def stop_confirmed(speed) -> bool:
    number = finite_number(speed)
    return number is not None and abs(number) <= STOP_SPEED_M_S


class MotionIpc:
    def __init__(self, reader, *, production=None, mission=None, brake=None, nav=None,
                 inhibit_file=None):
        self.reader = reader
        self.production = production
        self.mission = mission
        self.brake = brake
        self.nav = nav
        self.inhibit_file = inhibit_file
        self.paused = False
        self.last_reason = None

    def command(self, operation, actor_id, actor, request_id, payload):
        if (operation not in MOTION_OPERATIONS or type(actor_id) is not int or actor_id <= 0 or
                type(actor) is not str or not _ACTOR.fullmatch(actor) or
                type(request_id) is not str or not _ID.fullmatch(request_id) or
                type(payload) is not dict):
            raise ValueError('Invalid motion identity')
        result = {'id': request_id, 'actor_id': actor_id, 'op': operation}
        lock = getattr(self.reader, 'lock', None)
        if lock is None:
            return self._dispatch(operation, payload, result)
        with lock:
            return self._dispatch(operation, payload, result)

    def _dispatch(self, operation, payload, result):
        try:
            if operation == 'MOTION_STATUS':
                return dict(result, **self.snapshot())
            if operation == 'MOTION_STOP':
                return dict(result, **self._stop())
            if operation == 'MOTION_PAUSE':
                return dict(result, **self._pause())
            if operation == 'MOTION_RESUME':
                return dict(result, **self._resume())
            return dict(result, **self._start(payload))
        except Exception as exc:
            reason = str(exc) or type(exc).__name__
            self.last_reason = reason
            return dict(result, state='BLOCKED', error=reason, auto_resume=False)

    def snapshot(self) -> dict:
        loop = self._loop()
        view = getattr(loop, 'last_view', {}) if loop is not None else {}
        if not isinstance(view, dict):
            view = {}
        mission = self.mission.snapshot() if self.mission is not None and hasattr(self.mission, 'snapshot') else {}
        speed = self._speed()
        return {
            'state': self._state(),
            'contour': self._contour(),
            'paused': self.paused or self._state() == 'PAUSED',
            'speed_m_s': speed,
            'speed_mps': speed,
            'stop_confirmed': stop_confirmed(speed),
            'stop_latch': self._stop_latch(),
            'armed': self._armed(),
            'pose_fresh': self._pose_fresh(),
            'apply': self._apply_held(),
            'auto_resume': False,
            'mission': mission if isinstance(mission, dict) else {},
            'traction': {
                'phase': view.get('phase'),
                'reason': view.get('reason'),
                'milliduty': view.get('milliduty'),
                'stop_confirmed': view.get('stop_confirmed'),
            } if loop is not None else None,
            'reason': self.last_reason,
        }

    def _start(self, payload):
        if self._mixed():
            raise RuntimeError('MIXED_CONTOUR')
        contour = self._contour()
        if contour is None:
            raise RuntimeError('MOTION_UNAVAILABLE')
        self._require_common_start_gates()
        if contour == 'first_motion':
            profile = payload.get('profile', LINEAR_PROFILE)
            if profile not in (None, LINEAR_PROFILE):
                raise RuntimeError('PROFILE')
            return self._start_first_motion()
        return self._start_mission(payload)

    def _pause(self):
        if self._state() != 'RUNNING':
            raise RuntimeError('PAUSE_NOT_RUNNING')
        loop = self._loop()
        if loop is not None:
            loop.pause()
            self._apply_brakes('OPERATOR_PAUSE')
        if self.mission is not None and getattr(self.mission, 'state', None) == 'RUNNING':
            self.mission.operator_pause()
            self._apply_brakes('OPERATOR_PAUSE')
        self.paused = True
        self.last_reason = 'OPERATOR_PAUSE'
        return {'state': 'REQUESTED', 'queued': True, 'paused': True, 'auto_resume': False}

    def _resume(self):
        if self._stop_latch():
            raise RuntimeError('STOP')
        if not (self.paused or self._state() == 'PAUSED'):
            raise RuntimeError('RESUME_NOT_PAUSED')
        self._require_common_start_gates()
        loop = self._loop()
        if loop is not None:
            if self._armed() is not True:
                raise RuntimeError('ARM_REQUIRED')
            loop.resume()
        if self.mission is not None and getattr(self.mission, 'state', None) == 'PAUSED':
            if self._armed() is not False:
                raise RuntimeError('DISARMED_REQUIRED')
            self.mission.operator_resume()
        self.paused = False
        self.last_reason = None
        return {'state': 'REQUESTED', 'queued': True, 'paused': False, 'auto_resume': False}

    def _stop(self):
        if self.production is not None:
            latch = getattr(self.production, 'latch_for_brake', None)
            if callable(latch):
                try:
                    latch()
                except TypeError:
                    latch(None)
            elif hasattr(self.production, '_latch'):
                self.production._latch()
        loop = self._loop()
        if loop is not None:
            loop.stop()
        if self.mission is not None and hasattr(self.mission, 'operator_stop'):
            self.mission.operator_stop()
        self._apply_brakes('MOTION_STOP')
        self.paused = False
        self.last_reason = 'STOP'
        return {'state': 'REQUESTED', 'queued': True, 'stop': True, 'auto_resume': False}

    def _start_first_motion(self):
        if self._armed() is not True:
            raise RuntimeError('ARM_REQUIRED')
        loop = self._loop()
        if loop is None:
            raise RuntimeError('TRACTION_LOOP_MISSING')
        mission = getattr(loop, 'mission', None)
        if getattr(mission, 'stop_latched', False) or getattr(getattr(loop, 'transport', None), 'stop_latched', False):
            raise RuntimeError('STOP')
        if getattr(mission, 'reason', None) == 'MISSION_COMPLETE' or getattr(mission, 'phase', None) == 'complete':
            loop.rearm_after_complete()
        if getattr(getattr(loop, 'state', None), 'terminal', False) or getattr(mission, 'terminal', False):
            raise RuntimeError('NO_AUTOMATIC_RESUME')
        loop.start()
        self.paused = False
        self.last_reason = None
        return {'state': 'REQUESTED', 'queued': True, 'contour': 'first_motion', 'auto_resume': False}

    def _start_mission(self, payload):
        if self.mission is None:
            raise RuntimeError('MISSION_UNAVAILABLE')
        if self._armed() is not False:
            raise RuntimeError('DISARMED_REQUIRED')
        state = getattr(self.mission, 'state', None)
        if state == 'COMPLETED':
            raise RuntimeError('MISSION_UPLOAD_REQUIRED')
        if state == 'FAILED':
            raise RuntimeError('Потрібне окреме приймання після помилки')
        if state == 'PAUSED':
            raise RuntimeError('RESUME_REQUIRED')
        self.mission.admit_execution()
        self.paused = False
        self.last_reason = None
        return {'state': 'REQUESTED', 'queued': True, 'contour': 'mission_owner', 'auto_resume': False}

    def _require_common_start_gates(self):
        if self._stop_latch():
            raise RuntimeError('STOP')
        speed = self._speed()
        if speed is None:
            raise RuntimeError('SPEED_UNCONFIRMED')
        if not stop_confirmed(speed):
            raise RuntimeError('NOT_STATIONARY')
        if not self._pose_fresh():
            raise RuntimeError('STALE_OPTICAL_POSE')
        if not self._apply_held():
            raise RuntimeError('APPLY_REQUIRED')
        if self._inhibit_blocked():
            raise RuntimeError('INHIBIT')

    def _loop(self):
        return getattr(self.production, 'traction_loop', None) if self.production is not None else None

    def _mixed(self):
        return self._loop() is not None and self.mission is not None

    def _contour(self):
        if self._mixed():
            return 'mixed'
        if self._loop() is not None:
            return 'first_motion'
        if self.mission is not None:
            return 'mission_owner'
        return None

    def _state(self):
        if self._stop_latch() and (self.paused or getattr(self._loop(), 'mission', None) is not None):
            loop = self._loop()
            if loop is not None and (getattr(getattr(loop, 'mission', None), 'stop_latched', False)
                                     or getattr(getattr(loop, 'state', None), 'phase', None) is not None
                                     and str(getattr(loop.state.phase, 'value', loop.state.phase)) == 'STOPPED'):
                return 'STOPPED'
        loop = self._loop()
        if loop is not None:
            if getattr(loop, 'paused', False) or self.paused:
                return 'PAUSED'
            mission = getattr(loop, 'mission', None)
            if getattr(mission, 'stop_latched', False) or getattr(getattr(loop, 'state', None), 'terminal', False) and getattr(mission, 'reason', None) == 'STOP':
                return 'STOPPED'
            if getattr(mission, 'reason', None) == 'MISSION_COMPLETE' or getattr(mission, 'phase', None) == 'complete':
                return 'COMPLETE'
            if getattr(getattr(loop, 'state', None), 'started', False) or getattr(mission, 'started', False):
                return 'RUNNING'
            return 'IDLE'
        if self.mission is not None:
            state = getattr(self.mission, 'state', None)
            if state == 'RUNNING':
                return 'RUNNING'
            if state == 'PAUSED':
                return 'PAUSED'
            if state in ('HOLD',):
                return 'PAUSED' if self.paused else 'HOLD'
            if state == 'COMPLETED':
                return 'COMPLETE'
            if state == 'FAILED':
                return 'FAILED'
            return state or 'IDLE'
        return 'IDLE'

    def _speed(self):
        loop = self._loop()
        if loop is not None and hasattr(loop, '_snapshot'):
            try:
                now = float(self.reader.clock())
                snap = loop._snapshot(now)
                speed = finite_number(snap.get('speed_m_s') if isinstance(snap, dict) else None)
                if speed is not None:
                    return speed
            except Exception:
                pass
        if self.mission is not None and hasattr(self.mission, 'snapshot'):
            try:
                mission = self.mission.snapshot()
                speed = finite_number(mission.get('speed_m_s') if isinstance(mission, dict) else None)
                if speed is not None:
                    return speed
            except Exception:
                pass
        nav = self.nav.snapshot() if self.nav is not None and hasattr(self.nav, 'snapshot') else {}
        if isinstance(nav, dict):
            return finite_number(nav.get('speed_m_s'))
        return None

    def _pose_fresh(self):
        nav = self.nav.snapshot() if self.nav is not None and hasattr(self.nav, 'snapshot') else {}
        if isinstance(nav, dict) and nav.get('pose_fresh') is True:
            return True
        loop = self._loop()
        if loop is not None and hasattr(loop, '_snapshot'):
            try:
                snap = loop._snapshot(float(self.reader.clock()))
                return isinstance(snap, dict) and snap.get('pose_fresh') is True
            except Exception:
                return False
        return False

    def _armed(self):
        messages = getattr(self.reader, 'messages', None)
        if not isinstance(messages, dict):
            return None
        sample = messages.get('HEARTBEAT')
        if not (isinstance(sample, tuple) and len(sample) == 2):
            return None
        try:
            now = float(self.reader.clock())
            age = now - float(sample[0])
            if not (math.isfinite(age) and 0.0 <= age < 1.5):
                return None
            return bool(int(getattr(sample[1], 'base_mode', 0)) & 128)
        except (TypeError, ValueError, AttributeError):
            return None

    def _stop_latch(self):
        if self.production is None:
            return False
        if getattr(self.production, 'stop_latch', None) is True:
            return True
        core = getattr(getattr(self.production, 'core', None), 'snapshot', lambda: None)()
        return bool(core is not None and getattr(core, 'stop_latch', False) is True)

    def _apply_held(self):
        brake = self.brake
        if brake is not None and getattr(brake, 'hold_only', False) is True:
            return True
        phase = getattr(brake, 'phase', None) if brake is not None else None
        if phase in ('APPLY', 'APPLIED', 'HOLD', 'BENCH_WAIT_APPLY'):
            return True
        loop = self._loop()
        extra = {}
        if self.production is not None and callable(getattr(self.production, 'traction_snapshot', None)):
            try:
                extra = self.production.traction_snapshot() or {}
            except Exception:
                extra = {}
        physical = extra.get('brake_physical') if isinstance(extra, dict) else None
        if physical in ('APPLIED', 'APPLY'):
            return True
        if loop is not None and hasattr(loop, '_snapshot'):
            try:
                snap = loop._snapshot(float(self.reader.clock()))
                if isinstance(snap, dict) and snap.get('brake_physical') in ('APPLIED', 'APPLY'):
                    return True
                if isinstance(snap, dict) and snap.get('hold_only') is True:
                    return True
            except Exception:
                return False
        return False

    def _inhibit_blocked(self):
        path = self.inhibit_file
        if path and os.path.isfile(path):
            return True
        return False

    def _apply_brakes(self, reason):
        loop = self._loop()
        if loop is not None:
            brakes = getattr(loop, 'brakes', None)
            if brakes is not None and hasattr(brakes, 'request_apply'):
                brakes.request_apply(reason)
                return
        if self.brake is not None and hasattr(self.brake, 'apply'):
            try:
                self.brake.apply()
            except Exception:
                pass
        if self.mission is not None and callable(getattr(self.mission, 'brake_command', None)):
            pass
