"""Tablet brake permit for unpowered reposition. Not the DAY 30 GO/15 s cycle.

Lease stays 350 ms. APPLY, STOP, and loss of this permit command HOLD.
ELRS presence, CH8, and ELRS loss are not inputs. Traction stays closed.
A restored KEEP does not release; only a new explicit RELEASE does.
"""
import math

from production_stop.brake_link import BrakeLink


class _Rejected(ValueError):
    pass


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except (OverflowError, ValueError):
        return False


class WebManualBrakeLink(BrakeLink):
    isolated_service = True
    manual_service = True
    wire_name = b'UGVWEBMAN1'
    SERVICE = 3

    def __init__(self, reader, disarm, stop, encoder, *, inhibited,
                 diagnostic_armed=lambda: False, **kwargs):
        kwargs.pop('web_confirm', None)
        kwargs.pop('web_direct', None)
        rc_snapshot = kwargs.pop('rc_snapshot', lambda: None)
        super().__init__(reader, disarm, stop, encoder, rc_snapshot,
                         hold_only=True, **kwargs)
        self.inhibited = inhibited
        self.diagnostic_armed = diagnostic_armed
        self.web_actor_id = None
        self.web_keep_at = None
        self.permit_id = None
        self.front_at = None
        self.ready_epoch = None
        self.phase = 'BENCH_WAIT_APPLY'
        self.wait_reason = 'BENCH_WAITING_FIRST_HEARTBEAT'
        self.release_deadline = None
        self.setup_deadline = None
        self.confirm_deadline = None

    def cancel_permit(self, reason):
        self.permit_id = None
        self.web_actor_id = None
        self.web_keep_at = None
        self.confirm_deadline = None
        self.release_deadline = None
        self.fault_reason = reason

    def cancel_service(self, reason):
        # APPLY/STOP end the permit and stay eligible for a later explicit RELEASE.
        # They do not finish the process the way the diagnostic cycle does.
        self.cancel_permit(reason)
        if self.phase == 'BENCH_RELEASE':
            self.phase = 'BENCH_READY'

    def observe_front(self, contact, observed_at):
        if contact == 'RELEASED':
            self.front_at = observed_at
            return
        self.front_at = None
        if self.permit_id is not None or self.phase == 'BENCH_RELEASE':
            self.cancel_service('BENCH_GPIO_STOP' if contact == 'PRESSED' else 'BENCH_GPIO_UNKNOWN')

    def owner_lost(self):
        self.cancel_permit('BENCH_OWNER_LOST')
        self.ready_epoch = None
        if self.phase != 'BENCH_WAIT_APPLY':
            self.phase = 'BENCH_WAIT_APPLY'
            self.wait_reason = 'BRAKE_HEARTBEAT_UNAVAILABLE'
        super().owner_lost()

    def _fail(self, reason):
        self.cancel_permit(reason)
        self.phase = 'BENCH_WAIT_APPLY'
        self.wait_reason = reason
        self.stop.latch_for_brake()

    def _profile(self, now, hb):
        if (hb.base_mode & 128 or hb.custom_mode != 4 or not self.inhibited() or self.stop.storage_fault or
                not self.stop.committed_latch or not self.stop.core.snapshot().stop_latch or
                self.stop.bench.disarm_pending()):
            return None, 'BENCH_PRECONDITION_LOST'
        if self.front_at is None or not _finite(self.front_at) or not 0 <= now - self.front_at < .5:
            return None, 'BENCH_GPIO_UNAVAILABLE'
        params = self.parameters()
        service = params.get('UGVB_SERVICE', {}).get('value')
        if service is None:
            return None, 'BRAKE_UGVB_SERVICE_UNREAD'
        if service != self.SERVICE:
            return None, 'BRAKE_UGVB_SERVICE_MISMATCH'
        for name, expected in (('UGVB_CH_APPLY', 999), ('UGVB_CH_RELEASE', 2000)):
            if params.get(name, {}).get('value') != expected:
                return None, 'BRAKE_RC_PROFILE_UNVERIFIED'
        options = params.get('RC_OPTIONS', {}).get('value')
        if (params.get('UGVB_APPLY_ONLY', {}).get('value') != 0 or
                not _finite(options) or options < 0 or not int(options) & 2):
            return None, 'BRAKE_WEB_PROFILE_UNVERIFIED'
        # Intentionally do not read rc_snapshot, rc_health, CH3, or CH8.
        return self.HOLD, None

    def _fresh_hold(self, now):
        return (self.last_state == self.HOLD and self.last_sent is not None
                and 0 <= now - self.last_sent < self.LEASE)

    def web_release_blocker(self, now):
        if self.diagnostic_armed():
            return 'BRAKE_DIAGNOSTIC_ARMED'
        if self.phase == 'BENCH_RELEASE' or self.permit_id is not None:
            return 'BRAKE_RELEASE_ALREADY_REQUESTED'
        if self.phase != 'BENCH_READY' or not self._fresh_hold(now):
            return 'BRAKE_HOLD_LEASE_UNAVAILABLE'
        if self.ready_epoch != self.reader.heartbeat_safety_serial:
            return 'BRAKE_HOLD_LEASE_UNAVAILABLE'
        try:
            request, reason = self._profile(now, self._heartbeat(now))
        except Exception as exc:
            # BrakeLink raises disarm_control.engine.Rejected. Do not import that
            # module here: on Windows its import pulls fcntl. Any heartbeat
            # refusal blocks RELEASE.
            if exc.__class__.__name__ != 'Rejected':
                raise
            return 'BRAKE_OWNER_LINK_UNAVAILABLE'
        return reason if reason or request != self.HOLD else None

    def accept_web_release(self, request_id, actor_id=None):
        if self.web_release_blocker(self.reader.clock()):
            return False
        now = self.reader.clock()
        self.permit_id = request_id
        self.request_id = request_id
        self.web_actor_id = actor_id
        self.web_keep_at = now
        self.release_deadline = None
        self.fault_reason = None
        return True

    def keep_web_release(self, request_id, actor_id, now):
        if (self.phase not in ('BENCH_READY', 'BENCH_RELEASE') or request_id != self.permit_id
                or actor_id != self.web_actor_id or self.web_keep_at is None):
            return False
        if (not _finite(now) or not 0 <= now - self.web_keep_at < self.LEASE
                or self.ready_epoch != self.reader.heartbeat_safety_serial):
            self.cancel_service('BENCH_WEB_LEASE_LOST')
            return False
        self.web_keep_at = now
        return True

    def _state(self, now, hb):
        if self.diagnostic_armed():
            self.cancel_service('BRAKE_DIAGNOSTIC_ARMED')
            return self.HOLD
        request, reason = self._profile(now, hb)
        if self.phase == 'BENCH_WAIT_APPLY':
            if reason is None and request == self.HOLD:
                self.phase = 'BENCH_READY'
                self.ready_epoch = self.reader.heartbeat_safety_serial
                self.wait_reason = None
                self.fault_reason = None
            else:
                self.wait_reason = reason or 'BENCH_READY_CONDITION_UNMET'
            return self.HOLD
        if reason:
            self.cancel_permit(reason)
            self.phase = 'BENCH_WAIT_APPLY'
            self.wait_reason = reason
            return self.HOLD
        if (self.ready_epoch != self.reader.heartbeat_safety_serial or self.last_sent is None
                or not 0 <= now - self.last_sent < self.LEASE):
            self.cancel_permit('BRAKE_OWNER_LEASE_LOST')
            self.phase = 'BENCH_WAIT_APPLY'
            self.wait_reason = 'BRAKE_OWNER_LEASE_LOST'
            return self.HOLD
        if reason is None and self.permit_id is None:
            self.fault_reason = None
        if self.permit_id is None or self.web_keep_at is None:
            return self.HOLD
        if not 0 <= now - self.web_keep_at < self.LEASE:
            self.cancel_service('BENCH_WEB_LEASE_LOST')
            return self.HOLD
        if self.phase == 'BENCH_READY':
            self.phase = 'BENCH_RELEASE'
            return self.RELEASE
        return self.KEEP

    def traction_ready(self):
        return False

    def arbiter_state(self, now, *, stop=False, boundary=False):
        """Command for the Codex arbiter. This object does not write servo PWM.

        The arbiter source name is WEB. WEB_MANUAL stays the internal mode.
        Traction is always zero. ELRS validity is not an input.
        """
        if stop or boundary or self.diagnostic_armed():
            return dict(stop=True, fresh=False, brake='APPLY', reset=False, traction=0)
        command_fresh = (self.phase in ('BENCH_READY', 'BENCH_RELEASE')
                         and self.last_sent is not None and _finite(now)
                         and 0 <= now - self.last_sent < self.LEASE)
        keep_ok = (command_fresh and self.phase == 'BENCH_RELEASE'
                   and self.permit_id is not None and self.web_keep_at is not None
                   and 0 <= now - self.web_keep_at < self.LEASE)
        return dict(stop=False, fresh=command_fresh,
                    brake='RELEASE' if keep_ok else 'APPLY',
                    reset=command_fresh and not keep_ok and self.phase == 'BENCH_READY'
                    and self.permit_id is None,
                    traction=0)
