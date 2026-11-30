"""One isolated brake cycle. Install only in the temporary bench owner tree."""

from disarm_control.engine import Rejected, finite
from .brake_link import BrakeLink


class BenchBrakeLink(BrakeLink):
    isolated_service = True
    wire_name = b'UGVBENCH01'
    setup_s = 30.0
    # CH8 / WEB_CH8 keep 3 s. Isolated WEB (UGVB_SERVICE=2) uses 15 s absolute window.
    # LEASE stays .350 via BrakeLink; KEEP must not extend the absolute deadline.
    _release_s_ch8 = 3.0
    _release_s_web = 15.0

    @property
    def release_s(self):
        return self._release_s_web if self.web_direct else self._release_s_ch8

    def __init__(self, reader, disarm, stop, encoder, rc_snapshot, *, inhibited, web_confirm=False, web_direct=False,
                 rc_interval_blocker=lambda: None, **kwargs):
        super().__init__(reader, disarm, stop, encoder, rc_snapshot,
                         hold_only=True, **kwargs)
        self.inhibited = inhibited
        if web_confirm and web_direct:
            raise ValueError('Brake command sources must be exclusive')
        self.web_confirm = web_confirm
        self.web_direct = web_direct
        self.rc_interval_blocker = rc_interval_blocker
        if web_direct:
            self.wire_name = b'UGVWEBBR01'
        self.web_actor_id = None
        self.web_keep_at = None
        self.confirm_deadline = None
        self.ready_epoch = None
        self.setup_deadline = reader.clock() + self.setup_s
        self.release_deadline = None
        self.front_at = None
        self.phase = 'BENCH_WAIT_APPLY'
        # Visible while WAIT_APPLY; never weakens gates ? only names the unmet condition.
        self.wait_reason = 'BENCH_WAITING_FIRST_HEARTBEAT'

    def cancel_service(self, reason):
        if self.phase != 'BENCH_FINISHED':
            self.phase, self.fault_reason = 'BENCH_FINISHED', reason
            self.wait_reason = None

    def observe_front(self, contact, observed_at):
        # The owner calls this under the reader lock before any journal I/O.
        if contact == 'RELEASED':
            self.front_at = observed_at
        else:
            if contact == 'PRESSED':
                expired = self.release_deadline is not None and observed_at >= self.release_deadline
                self.cancel_service('BENCH_WINDOW_EXPIRED' if expired else 'BENCH_GPIO_STOP')
            elif self.front_at is not None:
                self.cancel_service('BENCH_GPIO_UNKNOWN')
            self.front_at = None

    def owner_lost(self):
        if self.phase == 'BENCH_WAIT_APPLY':
            now = self.reader.clock()
            if not finite(now) or now >= self.setup_deadline:
                self.cancel_service('BENCH_WINDOW_EXPIRED')
            else:
                self.wait_reason = 'BRAKE_HEARTBEAT_UNAVAILABLE'
        else:
            self.cancel_service('BENCH_OWNER_LOST')
        super().owner_lost()

    def _heartbeat(self, now):
        try:
            return super()._heartbeat(now)
        except Rejected:
            if self.phase != 'BENCH_WAIT_APPLY':
                self.cancel_service('BENCH_HEARTBEAT_LOST')
            elif self.wait_reason is None:
                self.wait_reason = 'BRAKE_HEARTBEAT_UNAVAILABLE'
            raise

    def _fail(self, reason):
        self.cancel_service(reason)
        self.stop.latch_for_brake()

    def on_disarm(self, request_id, previous_active):
        self.cancel_service('BENCH_DISARM_REQUEST')
        super().on_disarm(request_id, previous_active)

    def _service_request(self, now, hb):
        if (hb.base_mode & 128 or not self.inhibited() or self.stop.storage_fault or
                not self.stop.committed_latch or not self.stop.core.snapshot().stop_latch or
                self.stop.bench.disarm_pending()):
            return None, 'BENCH_PRECONDITION_LOST'
        if self.front_at is None or not 0 <= now - self.front_at < .5:
            return None, 'BENCH_GPIO_UNAVAILABLE'
        params = self.parameters()
        expected_service = 2 if self.web_direct else 1
        service = params.get('UGVB_SERVICE', {}).get('value')
        if service is None:
            return None, 'BRAKE_UGVB_SERVICE_UNREAD'
        if service != expected_service:
            return None, 'BRAKE_UGVB_SERVICE_MISMATCH'
        for name, expected in (('UGVB_CH_APPLY', 999), ('UGVB_CH_RELEASE', 2000)):
            if params.get(name, {}).get('value') != expected:
                return None, 'BRAKE_RC_PROFILE_UNVERIFIED'
        # RC interval / ELRS freshness apply only to RC-authority service modes.
        if not self.web_direct:
            interval = self.rc_interval_blocker()
            if interval:
                return None, interval
        return self._operator_request(now, web_direct=self.web_direct)

    def _fresh_hold(self, now):
        return (self.last_state == self.HOLD and self.last_sent is not None
                and 0 <= now - self.last_sent < self.LEASE)

    def web_release_blocker(self, now):
        if not (self.web_confirm or self.web_direct):
            return 'BRAKE_SERVICE_CH8_ONLY'
        if self.phase != 'BENCH_READY' or self.confirm_deadline is not None:
            return 'BRAKE_RELEASE_ALREADY_REQUESTED' if self.confirm_deadline else 'BRAKE_HOLD_LEASE_UNAVAILABLE'
        if (now >= self.setup_deadline or not self._fresh_hold(now)
                or self.ready_epoch != self.reader.heartbeat_safety_serial):
            return 'BRAKE_HOLD_LEASE_UNAVAILABLE'
        try:
            request, reason = self._service_request(now, self._heartbeat(now))
        except Rejected:
            return 'BRAKE_OWNER_LINK_UNAVAILABLE'
        return reason or ('BRAKE_CH8_APPLY_REQUIRED' if request != self.HOLD else None)

    def accept_web_release(self, request_id, actor_id=None):
        self.request_id = request_id
        now = self.reader.clock()
        self.confirm_deadline = now + self.release_s
        if self.web_direct:
            self.web_actor_id = actor_id
            self.web_keep_at = now
            self.release_deadline = self.confirm_deadline

    def keep_web_release(self, request_id, actor_id, now):
        if (not self.web_direct or self.phase not in ('BENCH_READY', 'BENCH_RELEASE')
                or request_id != self.request_id or actor_id != self.web_actor_id
                or self.web_keep_at is None):
            return False
        if (now >= self.release_deadline or not 0 <= now - self.web_keep_at < self.LEASE
                or self.ready_epoch != self.reader.heartbeat_safety_serial):
            self.cancel_service('BENCH_WEB_LEASE_LOST')
            return False
        self.web_keep_at = now
        return True

    def _state(self, now, hb):
        if self.phase == 'BENCH_FINISHED':
            return self.HOLD
        deadline = self.release_deadline if self.release_deadline is not None else self.setup_deadline
        if now >= deadline or (self.phase == 'BENCH_READY' and self.confirm_deadline is not None
                               and now >= self.confirm_deadline):
            self.cancel_service('BENCH_WINDOW_EXPIRED')
            return self.HOLD
        request, reason = self._service_request(now, hb)
        if self.phase == 'BENCH_WAIT_APPLY':
            if request == self.HOLD:
                self.phase = 'BENCH_READY'
                self.ready_epoch = self.reader.heartbeat_safety_serial
                self.wait_reason = None
                # WEB: operator accept window starts at READY — boot/WAIT_APPLY must not burn it.
                # Does not extend an already-expired permit; only arms the window on first READY.
                if self.web_direct:
                    self.setup_deadline = now + self.setup_s
            else:
                # CH8 profiles still need APPLY; WEB_ONLY returns HOLD without CH8.
                self.wait_reason = reason or ('BRAKE_CH8_APPLY_REQUIRED'
                                              if not self.web_direct else 'BENCH_READY_CONDITION_UNMET')
            return self.HOLD
        if (self.ready_epoch != self.reader.heartbeat_safety_serial or self.last_sent is None
                or not 0 <= now - self.last_sent < self.LEASE):
            self.cancel_service('BRAKE_OWNER_LEASE_LOST')
            return self.HOLD
        if reason:
            self.cancel_service(reason)
            return self.HOLD
        if self.web_direct:
            if self.web_keep_at is None:
                return self.HOLD
            if not 0 <= now - self.web_keep_at < self.LEASE:
                self.cancel_service('BENCH_WEB_LEASE_LOST')
                return self.HOLD
            if self.phase == 'BENCH_READY':
                self.phase = 'BENCH_RELEASE'
                return self.RELEASE
            return self.KEEP
        if self.phase == 'BENCH_READY':
            if request == self.RELEASE:
                if self.web_confirm and self.confirm_deadline is None:
                    self.cancel_service('BENCH_WEB_CONFIRM_REQUIRED')
                    return self.HOLD
                self.phase = 'BENCH_RELEASE'
                self.release_deadline = now + self.release_s
                return self.RELEASE
            return self.HOLD
        if request != self.RELEASE:
            self.cancel_service('BENCH_CH8_LEFT_RELEASE')
            return self.HOLD
        return self.KEEP

    def _release_sent(self):
        self.stop.record_brake_result('BENCH_RELEASE_SENT', self.request_id,
                                      'PHYSICAL_POSITION_UNCONFIRMED')
