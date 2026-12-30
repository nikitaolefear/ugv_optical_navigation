"""Production Owner serial tick for traction.

Uses the Owner process that already owns the Pixhawk fd and encoder.
Does not open a second serial port. Timeout and close publish milliduty 0.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from brake_traction import HARDWARE_BLOCKER, BrakeTractionCoordinator  # noqa: E402
from controlled_mission_state import ControlledMissionState, MissionPhase  # noqa: E402
from linear_traction_mission import (  # noqa: E402
    TIMEOUT_S,
    LinearTractionMission,
    unlocked_locks,
)
from linear_controller import PoseSample  # noqa: E402
from owner_traction_transport import (  # noqa: E402
    LEASE_S,
    OwnerTractionTransport,
    TractionRefused,
)


def bind_serial_tick(owner_tick, loop):
    """Wrap the existing owner_tick. Same fd, no second port."""
    if owner_tick is None or loop is None:
        raise TractionRefused('OWNER_TICK_REQUIRED')

    def wrapped(fd):
        owner_tick(fd)
        loop.tick(fd)

    return wrapped


class ProductionTractionLoop:
    def __init__(self, owner, *, encoder, reader, brake=None, nav=None,
                 diagnostics=None, write=None):
        if owner is None or reader is None:
            raise TractionRefused('OWNER_REQUIRED')
        if getattr(owner, 'traction_loop', None) is not None:
            raise TractionRefused('OWNER_ALREADY_HAS_TRACTION_LOOP')
        self.owner = owner
        self.reader = reader
        self.nav = nav
        self.transport = OwnerTractionTransport(encoder=encoder, write=write)
        self.mission = LinearTractionMission(self.transport)
        self.state = ControlledMissionState()
        self.brakes = BrakeTractionCoordinator(brake, diagnostics)
        self.last_fd = None
        self.last_tick_at = None
        self.started_at = None
        self.closed = False
        self.last_view = {}
        self.paused = False
        owner.traction_loop = self

    def start(self) -> None:
        if self.paused:
            raise TractionRefused('PAUSED')
        self.state.start()
        if self.started_at is None:
            try:
                self.started_at = float(self.reader.clock())
            except (TypeError, ValueError, AttributeError):
                self.started_at = 0.0

    def pause(self) -> None:
        if self.state.terminal or self.mission.stop_latched:
            raise TractionRefused('STOP')
        self.paused = True
        self.state.pause()
        self.mission.pause()
        self.brakes.request_apply('OPERATOR_PAUSE')
        self._hold_fd('OPERATOR_PAUSE')

    def resume(self) -> None:
        if self.state.terminal or self.mission.stop_latched or self.transport.stop_latched:
            raise TractionRefused('STOP')
        if not self.paused:
            raise TractionRefused('RESUME_NOT_PAUSED')
        if not self.mission.stop_confirmed:
            raise TractionRefused('NOT_STATIONARY')
        self.paused = False
        self.state.resume()
        self.mission.resume()

    def rearm_after_complete(self) -> None:
        if self.mission.stop_latched or self.transport.stop_latched or self.state.reason == 'STOP':
            raise TractionRefused('STOP')
        self.paused = False
        self.state.rearm_after_complete()
        self.mission.rearm_after_complete()
        self.started_at = None

    def stop(self) -> None:
        self.paused = False
        self.state.stop()
        self.mission.stop()
        self._zero_fd('STOP')

    def reset(self) -> None:
        raise TractionRefused('STOP_RESET_FORBIDDEN')

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.state.stop()
        self.mission.stop()
        self._zero_fd('CLOSED')
        if getattr(self.owner, 'traction_loop', None) is self:
            self.owner.traction_loop = None

    def tick(self, fd) -> dict:
        if self.closed:
            return self._publish_zero(fd, 'CLOSED')
        self.last_fd = fd
        try:
            now = float(self.reader.clock())
        except (TypeError, ValueError, AttributeError):
            return self._halt(fd, 'STALE_HEARTBEAT')
        if self.last_tick_at is not None and now + 1e-9 < self.last_tick_at:
            return self._halt(fd, 'CLOCK_FAULT')
        self.last_tick_at = now
        snapshot = self._snapshot(now)
        elapsed = None if self.started_at is None else now - self.started_at
        if elapsed is not None and elapsed > TIMEOUT_S:
            return self._halt(fd, 'TIMEOUT')
        if self.paused:
            self.brakes.request_apply('OPERATOR_PAUSE')
            pose = self._pose(snapshot)
            ctx = self._ctx(snapshot, now, elapsed)
            if pose is None:
                return self._publish_zero(fd, 'OPERATOR_PAUSE')
            view = self.mission.tick(pose, unlocked_locks(), ctx, fd)
            view = dict(view, phase='PAUSED', mission_reason='OPERATOR_PAUSE',
                        auto_resume=False, mock=False)
            self.last_view = view
            return view
        if snapshot.get('cutoff_active') is not False:
            self.brakes.request_apply('STOP_CUTOFF')
            return self._halt(fd, 'STOP_CUTOFF')
        if snapshot.get('owner_fresh') is not True:
            return self._halt(fd, 'OWNER_LOST')
        if snapshot.get('rc_fresh') is not True:
            return self._halt(fd, 'RC_LOST')
        if snapshot.get('telemetry_fresh') is not True:
            return self._halt(fd, 'TELEMETRY_LOST')
        if snapshot.get('movement_permission') is not True:
            return self._halt(fd, 'MOVEMENT_PERMISSION')
        if snapshot.get('mode') == 0:
            self.brakes.request_apply('NATIVE_MANUAL_THROTTLE_PATH')
            return self._halt(fd, 'NATIVE_MANUAL_THROTTLE_PATH')
        if snapshot.get('mode') != 15:
            self.brakes.request_apply('GUIDED_REQUIRED')
            return self._halt(fd, 'GUIDED_REQUIRED')
        phase = self.state.observe(snapshot)
        if phase['phase'] == MissionPhase.STOPPED.value:
            self.brakes.request_apply(phase['reason'] or 'STOP')
            return self._halt(fd, phase['reason'] or 'STOP')
        if phase['phase'] == MissionPhase.FAULT.value:
            self.brakes.request_apply(phase['reason'] or 'FAULT')
            return self._halt(fd, phase['reason'] or 'FAULT')
        brake_blocks = self.brakes.motion_blocks(snapshot)
        if not phase['allow_nonzero']:
            pose = self._pose(snapshot)
            ctx = self._ctx(snapshot, now, elapsed)
            view = self.transport.publish(fd, 0.0, ctx)
            view = dict(view, phase=phase['phase'], mission_reason=phase['reason'],
                        brake_blocks=brake_blocks, hardware_blocker=HARDWARE_BLOCKER,
                        auto_resume=False, mock=False)
            self.last_view = view
            return view
        if brake_blocks:
            self.brakes.request_apply(brake_blocks[0])
            return self._halt(fd, brake_blocks[0])
        pose = self._pose(snapshot)
        if pose is None:
            return self._halt(fd, 'STALE_OPTICAL_POSE')
        locks = unlocked_locks()
        locks.stop_latch = snapshot.get('stop') is not False
        locks.movement_allowed = snapshot.get('movement_permission') is True
        locks.tx_enabled = snapshot.get('tx_enabled') is True
        locks.release_active = snapshot.get('release_active') is True
        locks.hardware_repair_confirmed = snapshot.get('hardware_repair_confirmed') is True
        # HOLD-only armed block stays on GatedLinearMotion for non-mission
        # ticks. TRACTION_ENABLED is a separate admitted state: DISARMED still
        # zeroed above, ARM alone already rejected, so the planner may run.
        locks.armed = False
        ctx = self._ctx(snapshot, now, elapsed)
        if not self.mission.started and not self.mission.paused:
            self.mission.start()
        view = self.mission.tick(pose, locks, ctx, fd)
        if view.get('reason') == 'MISSION_COMPLETE' or view.get('phase') == 'complete':
            self.brakes.request_apply('MISSION_COMPLETE')
            self.state.terminal = True
            self.state.started = False
            self.state.allow_nonzero = False
            self.state.reason = 'MISSION_COMPLETE'
        view = dict(view, phase=self.state.phase.value, mission_reason=self.state.reason,
                    brake_blocks=[], hardware_blocker=HARDWARE_BLOCKER, auto_resume=False)
        self.last_view = view
        return view

    def _snapshot(self, now: float) -> dict:
        owner = self.owner
        reader = self.reader
        nav = self.nav
        stop = False
        if getattr(owner, 'stop_latch', None) is True:
            stop = True
        core = getattr(getattr(owner, 'core', None), 'snapshot', lambda: None)()
        if core is not None and getattr(core, 'stop_latch', False) is True:
            stop = True
        hb = None
        messages = getattr(reader, 'messages', None)
        if isinstance(messages, dict):
            entry = messages.get('HEARTBEAT')
            if isinstance(entry, tuple) and len(entry) == 2:
                hb = entry
        heartbeat_fresh = False
        armed = None
        if hb is not None:
            try:
                age = now - float(hb[0])
                heartbeat_fresh = math.isfinite(age) and 0.0 <= age <= 1.5
                armed = bool(int(getattr(hb[1], 'base_mode', 0)) & 128)
            except (TypeError, ValueError, AttributeError):
                heartbeat_fresh = False
                armed = None
        nav_snap = nav.snapshot() if nav is not None and hasattr(nav, 'snapshot') else {}
        if not isinstance(nav_snap, dict):
            nav_snap = {}
        pose_fresh = nav_snap.get('pose_fresh') is True
        extra = getattr(owner, 'traction_snapshot', lambda: {})()
        if not isinstance(extra, dict):
            extra = {}
        cutoff_active = True
        hook = getattr(owner, 'stop_cutoff', None)
        last = getattr(hook, 'last', None) if hook is not None else None
        if isinstance(last, dict):
            decision = last.get('decision') if isinstance(last.get('decision'), dict) else last
            cutoff_active = (last.get('traction_authority') is not True
                             or decision.get('cutoff') is not False)
        mode = None
        if hb is not None:
            mode = getattr(hb[1], 'custom_mode', None)
        snapshot = {
            'stop': False if not stop else True,
            'cutoff_active': cutoff_active,
            'owner_fresh': extra.get('owner_fresh') is True,
            'rc_fresh': extra.get('rc_fresh') is True,
            'mode': mode,
            'fault': extra.get('fault') is True,
            'hold_only': self.brakes.hold_only(),
            'heartbeat_fresh': heartbeat_fresh,
            'telemetry_fresh': heartbeat_fresh and extra.get('telemetry_fresh') is True,
            'armed': armed is True,
            'operator_admission': extra.get('operator_admission') is True,
            'deployment_accepted': extra.get('deployment_accepted') is True,
            'mission_admission': extra.get('mission_admission') is True,
            'movement_permission': extra.get('movement_permission') is True,
            'pose_fresh': pose_fresh or extra.get('pose_fresh') is True,
            'tx_enabled': nav_snap.get('tx_enabled') is True,
            'release_active': extra.get('release_active') is True,
            'hardware_repair_confirmed': extra.get('hardware_repair_confirmed') is True,
            'inhibit': extra.get('inhibit') is not False or _inhibit(owner),
            'brake_physical': extra.get('brake_physical'),
            'brake_observation': extra.get('brake_observation'),
            'pwm_is_proof': extra.get('pwm_is_proof') is True,
            'ack_is_proof': extra.get('ack_is_proof') is True,
            'source': extra.get('source'),
            's_m': extra.get('s_m', nav_snap.get('s_m')),
            'speed_m_s': extra['speed_m_s'] if 'speed_m_s' in extra else nav_snap.get('speed_m_s'),
            'yaw_rad': extra.get('yaw_rad', nav_snap.get('yaw_rad', 0.0)),
            'steering': extra.get('steering', 0),
        }
        snapshot['fc'] = {'disarmed': armed is False, 'heartbeat_fresh': heartbeat_fresh}
        return snapshot

    def _pose(self, snapshot: dict):
        if snapshot.get('pose_fresh') is not True:
            return None
        s_m = snapshot.get('s_m')
        try:
            s_m = float(s_m)
        except (TypeError, ValueError):
            return None
        if not math.isfinite(s_m):
            return None
        try:
            yaw = float(snapshot.get('yaw_rad') or 0.0)
        except (TypeError, ValueError):
            yaw = 0.0
        raw_speed = snapshot.get('speed_m_s')
        try:
            speed = float(raw_speed)
        except (TypeError, ValueError):
            speed = float('nan')
        if not math.isfinite(speed):
            speed = float('nan')
        return PoseSample(s_m=s_m, yaw_rad=yaw, speed_m_s=speed, fresh=True)

    def _ctx(self, snapshot: dict, now: float, elapsed) -> dict:
        return {
            'stop': snapshot.get('stop') is not False,
            'cutoff_active': snapshot.get('cutoff_active') is not False,
            'owner_fresh': snapshot.get('owner_fresh') is True,
            'rc_fresh': snapshot.get('rc_fresh') is True,
            'mode': snapshot.get('mode'),
            'heartbeat_fresh': snapshot.get('heartbeat_fresh') is True,
            'pose_fresh': snapshot.get('pose_fresh') is True,
            'movement_permission': snapshot.get('movement_permission') is True,
            'inhibit': snapshot.get('inhibit') is not False,
            'fault': snapshot.get('fault') is True,
            'telemetry_fresh': snapshot.get('telemetry_fresh') is True,
            'brake_physical': snapshot.get('brake_physical'),
            'brake_observation': snapshot.get('brake_observation'),
            'pwm_is_proof': snapshot.get('pwm_is_proof') is True,
            'ack_is_proof': snapshot.get('ack_is_proof') is True,
            'steering': snapshot.get('steering', 0),
            'elapsed_s': 0.0 if elapsed is None else elapsed,
            'now_s': now,
            'lease_s': LEASE_S,
        }

    def _halt(self, fd, reason: str) -> dict:
        if reason == 'STOP' or self.state.phase is MissionPhase.STOPPED:
            self.state.stop()
            self.mission.stop()
        else:
            self.state.terminal = True
            self.state.allow_nonzero = False
            self.mission.terminal = True
        self.brakes.request_apply(reason)
        return self._publish_zero(fd, reason)

    def _hold_fd(self, reason: str) -> None:
        fd = self.last_fd
        if fd is None and self.transport.write is None:
            return
        try:
            now = float(self.reader.clock())
        except (TypeError, ValueError, AttributeError):
            now = 0.0
        ctx = {
            'stop': False,
            'cutoff_active': False,
            'owner_fresh': True,
            'rc_fresh': True,
            'heartbeat_fresh': True,
            'pose_fresh': True,
            'movement_permission': False,
            'inhibit': False,
            'fault': False,
            'telemetry_fresh': True,
            'mode': 15,
            'brake_physical': 'APPLIED',
            'brake_observation': 'OPERATOR_PHYSICAL',
            'now_s': now,
        }
        try:
            self.transport.publish(fd, 0.0, ctx)
        except Exception:
            pass
        self.last_view = {'reason': reason, 'milliduty': 0, 'auto_resume': False, 'phase': 'paused'}

    def _zero_fd(self, reason: str) -> None:
        fd = self.last_fd
        if fd is None and self.transport.write is None:
            return
        try:
            now = float(self.reader.clock())
        except (TypeError, ValueError, AttributeError):
            now = 0.0
        ctx = {
            'stop': True,
            'cutoff_active': True,
            'owner_fresh': False,
            'rc_fresh': False,
            'heartbeat_fresh': False,
            'pose_fresh': False,
            'movement_permission': False,
            'inhibit': True,
            'fault': True,
            'telemetry_fresh': False,
            'now_s': now,
        }
        self.transport.latch_stop()
        try:
            self.transport.publish(fd, 0.0, ctx)
        except Exception:
            pass
        self.last_view = {'reason': reason, 'milliduty': 0, 'auto_resume': False}

    def _publish_zero(self, fd, reason: str) -> dict:
        try:
            now = float(self.reader.clock())
        except (TypeError, ValueError, AttributeError):
            now = 0.0
        ctx = {
            'stop': reason in ('STOP', 'STOP_CUTOFF'),
            'cutoff_active': True,
            'owner_fresh': False,
            'rc_fresh': False,
            'heartbeat_fresh': False,
            'pose_fresh': False,
            'movement_permission': False,
            'inhibit': True,
            'fault': reason not in ('STOP', 'STOP_CUTOFF'),
            'telemetry_fresh': False,
            'brake_physical': 'UNKNOWN',
            'brake_observation': None,
            'now_s': now,
        }
        if reason == 'STOP':
            self.transport.latch_stop()
        view = self.transport.publish(fd, 0.0, ctx)
        view = dict(view, phase=self.state.phase.value, reason=reason,
                    hardware_blocker=HARDWARE_BLOCKER, auto_resume=False, mock=False)
        self.last_view = view
        return view


def _inhibit(owner) -> bool:
    flag = getattr(owner, 'inhibit_blocked', None)
    if flag is True:
        return True
    if callable(flag):
        try:
            return bool(flag())
        except Exception:
            return True
    return False


def attach_production_traction(owner, *, encoder, reader, brake=None, nav=None,
                               diagnostics=None, write=None):
    """One traction loop on the existing Owner. Does not open serial."""
    return ProductionTractionLoop(
        owner, encoder=encoder, reader=reader, brake=brake, nav=nav,
        diagnostics=diagnostics, write=write,
    )
