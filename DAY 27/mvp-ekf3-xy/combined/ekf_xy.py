"""One static EKF window per Owner process. Called on its existing serial tick."""
import math
import secrets


class StaticXYWindow:
    duration = 8.0
    tail = 1.0
    send_interval = .1
    max_rtt_ns = 50_000_000

    def __init__(self, clock, probe, source, marker, safe, idle, log_ready, build, send):
        self.clock, self.probe, self.source = clock, probe, source
        self.marker, self.safe, self.idle = marker, safe, idle
        self.log_ready, self.build, self.send = log_ready, build, send
        self.token = secrets.token_hex(16)
        self.state = 'CLOSED'
        self.reason = None
        self.started = self.stopped = self.last_attempt = self.last_sync = None
        self.last_capture = None
        self.sent = []
        self.anchor_before = self.anchor_after = None
        self.ekf = None
        self.xy = []

    def stop(self, reason):
        if self.state != 'TERMINAL':
            self.state, self.reason, self.stopped = 'TERMINAL', reason, self.clock()

    def hold_transport(self):
        return (self.state == 'ACTIVE' or
                (self.stopped is not None and
                 (self.reason == 'WRITE_FAULT' or self.clock() - self.stopped < self.tail)))

    def anchor_valid(self):
        anchor = self.probe.anchor
        return (self.probe.at(self.probe.mono_ns()) is not None and
                0 <= anchor['after_ns'] - anchor['before_ns'] <= self.max_rtt_ns)

    def allowed(self):
        return (self.marker(self.token) and self.safe() and self.idle()
                and self.anchor_valid() and self.source.read() == 2)

    def tick(self, fd, sync):
        if self.state == 'TERMINAL':
            return
        if self.state == 'CLOSED':
            if not self.marker(self.token):
                return
            if not self.allowed() or not self.log_ready():
                self.stop('ADMISSION_REFUSED')
                return
            self.started = self.clock()
            self.anchor_before = dict(self.probe.anchor)
            self.state = 'ACTIVE'
        try:
            if not self.allowed():
                self.stop('GUARD_LOST')
                return
            now = self.clock()
            if not 0 <= now - self.started < self.duration:
                self.stop('DEADLINE')
                return
            frame = self.build(now)
            if frame is None:
                self.stop('POSE_OR_ALIGNMENT_LOST')
                return
            if self.last_sync is None or now - self.last_sync >= 1:
                if not self.allowed() or not 0 <= self.clock() - self.started < self.duration:
                    self.stop('GUARD_OR_DEADLINE')
                    return
                if self.probe.poll(sync):
                    self.last_sync = self.clock()
            if (frame.usec == self.last_capture or
                    (self.last_attempt is not None and now - self.last_attempt < self.send_interval)):
                return
            if not self.allowed() or not 0 <= self.clock() - self.started < self.duration:
                self.stop('GUARD_OR_DEADLINE')
                return
            if not 0 <= self.clock() - frame.usec / 1e6 <= .2:
                self.stop('POSE_STALE_BEFORE_WRITE')
                return
            self.last_attempt, self.last_capture = self.clock(), frame.usec
            self.send(fd, frame)
            self.sent.append((frame.usec, self.last_attempt, self.clock()))
            if self.clock() - self.started >= self.duration:
                self.stop('WRITE_FAULT')
        except (OSError, ValueError, TypeError, KeyError, ArithmeticError):
            # Any unknown write outcome closes this Owner generation.
            self.stop('WRITE_FAULT')

    def observe(self, msg):
        if (msg.get_srcSystem(), msg.get_srcComponent()) != (1, 1):
            return
        now = self.clock()
        if self.stopped is not None and self.anchor_valid():
            anchor = self.probe.anchor
            if anchor['before_ns'] > int(self.stopped * 1e9):
                self.anchor_after = dict(anchor)
        if self.state != 'ACTIVE':
            return
        kind = msg.get_type()
        if kind == 'EKF_STATUS_REPORT':
            self.ekf = (now, msg.flags)
        elif (kind == 'LOCAL_POSITION_NED' and len(self.xy) < 100
              and (not self.xy or now - self.xy[-1][0] >= .09)
              and all(math.isfinite(v) for v in (msg.x, msg.y, msg.z))):
            self.xy.append((now, msg.time_boot_ms, msg.x, msg.y, msg.z, self.ekf))

    def snapshot(self):
        return dict(state=self.state, reason=self.reason, token=self.token, started=self.started,
                    stopped=self.stopped, last_attempt=self.last_attempt, sent=list(self.sent),
                    anchor_before=self.anchor_before, anchor_after=self.anchor_after,
                    active_src=self.source.read(), ekf_sample=self.ekf, local_samples=list(self.xy),
                    transport_held=self.hold_transport(), movement_allowed=False)
