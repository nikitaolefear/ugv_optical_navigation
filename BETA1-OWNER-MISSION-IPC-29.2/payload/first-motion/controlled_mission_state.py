"""Explicit controlled-mission ARM/DISARMED state.

Does not send ARM, DISARM, or SET_MODE. Heartbeat base_mode bit 7 is observed
only. ARM alone never enables traction. The HOLD-only DISARMED gate remains:
WEB MANUAL / hold_only keeps traction at zero. Leaving DISARMED without the
independent admissions also keeps traction at zero. After STOP there is no
automatic resume.
"""
from __future__ import annotations

from enum import Enum


class MissionPhase(str, Enum):
    HOLD_DISARMED = 'HOLD_DISARMED'
    DISARMED_GATE = 'DISARMED_GATE'
    ARMED_UNADMITTED = 'ARMED_UNADMITTED'
    MISSION_READY = 'MISSION_READY'
    TRACTION_ENABLED = 'TRACTION_ENABLED'
    PAUSED = 'PAUSED'
    STOPPED = 'STOPPED'
    FAULT = 'FAULT'


INDEPENDENT_ADMISSIONS = (
    'operator_admission',
    'deployment_accepted',
    'mission_admission',
    'movement_permission',
)


def heartbeat_armed(snapshot: dict | None) -> bool | None:
    """True/False from HEARTBEAT. None if the bit is not confirmed."""
    snap = snapshot if isinstance(snapshot, dict) else {}
    if snap.get('heartbeat_fresh') is not True:
        return None
    if 'armed' in snap:
        return snap.get('armed') is True
    fc = snap.get('fc') if isinstance(snap.get('fc'), dict) else {}
    if 'disarmed' in fc:
        return fc.get('disarmed') is not True
    try:
        return bool(int(snap.get('base_mode', 0)) & 128)
    except (TypeError, ValueError):
        return None


def admissions_complete(snapshot: dict | None) -> bool:
    snap = snapshot if isinstance(snapshot, dict) else {}
    return all(snap.get(name) is True for name in INDEPENDENT_ADMISSIONS)


class ControlledMissionState:
    def __init__(self) -> None:
        self.phase = MissionPhase.HOLD_DISARMED
        self.reason = 'HOLD_DISARMED'
        self.started = False
        self.terminal = False
        self.allow_nonzero = False
        self.paused = False

    def start(self) -> None:
        if self.terminal:
            raise RuntimeError('NO_AUTOMATIC_RESUME')
        if self.paused:
            raise RuntimeError('PAUSED')
        if self.phase is not MissionPhase.MISSION_READY:
            raise RuntimeError(self.reason or 'NOT_MISSION_READY')
        self.started = True

    def pause(self) -> None:
        if self.terminal:
            raise RuntimeError('NO_AUTOMATIC_RESUME')
        self.paused = True
        self.started = False
        self.allow_nonzero = False
        self.phase = MissionPhase.PAUSED
        self.reason = 'OPERATOR_PAUSE'

    def resume(self) -> None:
        if self.terminal:
            raise RuntimeError('NO_AUTOMATIC_RESUME')
        if not self.paused:
            raise RuntimeError('RESUME_NOT_PAUSED')
        self.paused = False
        self.started = True
        self.reason = ''

    def rearm_after_complete(self) -> None:
        if self.reason == 'STOP' or self.phase is MissionPhase.STOPPED:
            raise RuntimeError('STOP')
        self.phase = MissionPhase.HOLD_DISARMED
        self.reason = 'HOLD_DISARMED'
        self.started = False
        self.terminal = False
        self.allow_nonzero = False
        self.paused = False

    def stop(self) -> None:
        self.terminal = True
        self.started = False
        self.allow_nonzero = False
        self.paused = False
        self.phase = MissionPhase.STOPPED
        self.reason = 'STOP'

    def reset(self) -> None:
        self.phase = MissionPhase.HOLD_DISARMED
        self.reason = 'HOLD_DISARMED'
        self.started = False
        self.terminal = False
        self.allow_nonzero = False
        self.paused = False

    def observe(self, snapshot: dict | None) -> dict:
        snap = snapshot if isinstance(snapshot, dict) else {}
        if self.terminal or snap.get('stop') is not False:
            self.stop()
            if snap.get('stop') is not False:
                self.reason = 'STOP'
            return self.view()
        if self.paused:
            self.started = False
            self.allow_nonzero = False
            self.phase = MissionPhase.PAUSED
            self.reason = 'OPERATOR_PAUSE'
            return self.view()
        if snap.get('fault') is True:
            self.terminal = True
            self.started = False
            self.allow_nonzero = False
            self.phase = MissionPhase.FAULT
            self.reason = 'FAULT'
            return self.view()
        if snap.get('hold_only') is not False:
            self.started = False
            self.allow_nonzero = False
            self.phase = MissionPhase.HOLD_DISARMED
            self.reason = 'HOLD_ONLY'
            return self.view()
        armed = heartbeat_armed(snap)
        if armed is None:
            self.started = False
            self.allow_nonzero = False
            self.phase = MissionPhase.FAULT
            self.reason = 'STALE_HEARTBEAT'
            self.terminal = True
            return self.view()
        if armed is False:
            if self.started:
                self.terminal = True
                self.reason = 'DISARMED_GATE'
                self.phase = MissionPhase.STOPPED
                self.allow_nonzero = False
                self.started = False
                return self.view()
            self.allow_nonzero = False
            self.phase = MissionPhase.DISARMED_GATE
            self.reason = 'DISARMED_GATE'
            return self.view()
        if not admissions_complete(snap):
            missing = [name for name in INDEPENDENT_ADMISSIONS if snap.get(name) is not True]
            self.allow_nonzero = False
            if self.started:
                self.terminal = True
                self.started = False
                self.phase = MissionPhase.STOPPED
                self.reason = 'ADMISSION_LOST'
                return self.view()
            self.phase = MissionPhase.ARMED_UNADMITTED
            self.reason = 'ARM_WITHOUT_ADMISSION:' + ','.join(missing)
            return self.view()
        if not self.started:
            self.allow_nonzero = False
            self.phase = MissionPhase.MISSION_READY
            self.reason = ''
            return self.view()
        self.allow_nonzero = True
        self.phase = MissionPhase.TRACTION_ENABLED
        self.reason = ''
        return self.view()

    def view(self) -> dict:
        return {
            'phase': self.phase.value,
            'reason': self.reason,
            'started': self.started,
            'terminal': self.terminal,
            'allow_nonzero': self.allow_nonzero,
            'paused': self.paused,
            'auto_resume': False,
            'arm_commanded': False,
        }
