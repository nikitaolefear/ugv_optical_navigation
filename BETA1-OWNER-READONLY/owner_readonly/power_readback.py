"""Transport-free one-shot readback state; the serial Owner supplies I/O."""
import math


PARAMETERS = (
    "CAN_P1_DRIVER", "CAN_P2_DRIVER", "CAN_P1_BITRATE", "CAN_D1_PROTOCOL",
    "CAN_D1_UC_NODE", "CAN_D1_UC_ESC_BM", "CAN_D1_UC_ESC_OF",
    "BATT_MONITOR", "BATT2_MONITOR",
)


class PowerReadback:
    """Create only on explicit admission; never queues a retry or a write."""

    def __init__(self, source, epoch):
        self.source = tuple(source)
        self.epoch = epoch
        self.queue = iter((*PARAMETERS, "AUTOPILOT_VERSION"))
        self.results = {}
        self.pending = None
        self.next_send = 0
        self.done = False

    def tick(self, now, *, source, epoch, fresh_disarmed, command_pending,
             request_parameter, request_version):
        if self.done:
            return
        if source != self.source or epoch != self.epoch or not fresh_disarmed:
            self.done = True
            self.pending = None
            return
        if self.pending:
            name, expires = self.pending
            if now < expires:
                return
            self.results[name] = None
            self.pending = None
        if command_pending or now < self.next_send:
            return
        name = next(self.queue, None)
        if name is None:
            self.done = True
            return
        self.next_send = now + 1
        self.pending = (name, now + 2)
        try:
            if name == "AUTOPILOT_VERSION":
                request_version(self.source)
            else:
                request_parameter(self.source, name)
        except OSError:
            self.results[name] = None
            self.pending = None
            self.done = True

    def observe(self, now, *, source, epoch, kind, value, name=None):
        if self.done or not self.pending or source != self.source or epoch != self.epoch:
            return False
        expected, expires = self.pending
        if now >= expires:
            return False
        if expected == "AUTOPILOT_VERSION":
            valid = kind == expected and type(value) is int and 0 <= value <= 0xffffffff
        else:
            valid = (kind == "PARAM_VALUE" and name == expected
                     and type(value) in (int, float) and math.isfinite(value))
        if not valid:
            return False
        self.results[expected] = value
        self.pending = None
        return True
