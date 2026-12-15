"""Owner-side STOP traction cutoff. Default is offline / no live TX.

Uses the existing Owner fd. Does not open a second serial port, ARM, RELEASE,
STOP RESET, or raise duty. Live TX stays off unless a later admitted install
calls OwnerCutoffHook.enable_live_tx(). Repo default remains live_tx=False.
"""
from __future__ import annotations

try:
    from .cutoff import evaluate_cutoff
    from .wire import CUTOFF, CutoffRefused, pack_cutoff, write_owner_fd
except ImportError:
    from cutoff import evaluate_cutoff
    from wire import CUTOFF, CutoffRefused, pack_cutoff, write_owner_fd


class OwnerStopCutoff:
    def __init__(self, *, encoder=None, write=None, live_tx=False):
        self.encoder = encoder
        self.write = write
        self.live_tx = live_tx is True
        self.latched = True
        self.last = {}
        self.published_bytes = 0

    def latch(self) -> None:
        self.latched = True

    def reset(self) -> None:
        raise CutoffRefused('STOP_RESET_FORBIDDEN')

    def tick(self, fd, ctx: dict | None = None) -> dict:
        ctx = dict(ctx or {})
        ctx.setdefault('previous_cutoff', self.latched)
        ctx.setdefault('explicit_reset', False)
        decision = evaluate_cutoff(ctx)
        if decision['cutoff']:
            self.latched = True
        packet = pack_cutoff(CUTOFF, now_s=float(ctx.get('now_s') or 0.0), encoder=self.encoder)
        written = 0
        if self.live_tx:
            result = write_owner_fd(fd, packet, write=self.write)
            written = int(result or 0)
        self.published_bytes = written
        self.last = {
            **decision,
            'wire_name': b'UGVSTOPC1',
            'cutoff_value': CUTOFF,
            # This packet is always STOP, even when the offline decision has no blockers.
            'traction_authority': False,
            'packet': packet,
            'written': written,
            'live_tx': self.live_tx,
            'latched': self.latched,
            'auto_resume': False,
            'live_set_mode_sent': False,
            'live_disarm_sent': False,
        }
        return self.last
