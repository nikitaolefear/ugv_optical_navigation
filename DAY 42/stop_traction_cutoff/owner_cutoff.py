"""Owner-side STOP traction cutoff. Default is offline / no live TX.

Uses the existing Owner fd. Does not open a second serial port, ARM, RELEASE,
STOP RESET, or raise duty. Live TX stays off unless a later admitted install
calls OwnerCutoffHook.enable_live_tx(). Repo default remains live_tx=False.

During an admitted motion session a short UGVTRPRM01 permit may replace
continuous UGVSTOPC1=1 as traction authority. Active STOP / inhibit / link-loss
still force UGVSTOPC1=1 and clear authority.
"""
from __future__ import annotations

try:
    from .cutoff import evaluate_cutoff
    from .traction_permit import (
        TractionPermitSession,
        absolute_cut_reasons,
        pack_permit,
    )
    from .wire import CUTOFF, CutoffRefused, pack_cutoff, write_owner_fd
except ImportError:
    from cutoff import evaluate_cutoff
    from traction_permit import (
        TractionPermitSession,
        absolute_cut_reasons,
        pack_permit,
    )
    from wire import CUTOFF, CutoffRefused, pack_cutoff, write_owner_fd


class OwnerStopCutoff:
    def __init__(self, *, encoder=None, write=None, live_tx=False):
        self.encoder = encoder
        self.write = write
        self.live_tx = live_tx is True
        self.latched = True
        self.last = {}
        self.published_bytes = 0
        self.permit_session = TractionPermitSession()

    def latch(self) -> None:
        self.latched = True
        self.permit_session.stop('LATCH')

    def reset(self) -> None:
        raise CutoffRefused('STOP_RESET_FORBIDDEN')

    def start_permit(self, *, operator_command: bool = False) -> dict:
        return self.permit_session.start(
            operator_command=operator_command,
        )

    def stop_permit(self, reason: str = 'STOP') -> dict:
        self.latched = True
        return self.permit_session.stop(reason)

    def tick(self, fd, ctx: dict | None = None) -> dict:
        ctx = dict(ctx or {})
        ctx.setdefault('previous_cutoff', self.latched)
        ctx.setdefault('explicit_reset', False)
        now_s = float(ctx.get('now_s') or 0.0)
        absolute = absolute_cut_reasons(ctx)
        decision = evaluate_cutoff(ctx)

        # Absolute blockers always win: TX STOP, no traction authority.
        if absolute or not self.permit_session.suppress_cutoff_tx(ctx):
            if absolute:
                self.latched = True
                self.permit_session.stop(absolute[0])
            elif decision['cutoff']:
                self.latched = True
            packet = pack_cutoff(CUTOFF, now_s=now_s, encoder=self.encoder)
            written = 0
            if self.live_tx:
                result = write_owner_fd(fd, packet, write=self.write)
                written = int(result or 0)
            self.published_bytes = written
            self.last = {
                **decision,
                'wire_name': b'UGVSTOPC1',
                'cutoff_value': CUTOFF,
                # STOP packets never grant authority by themselves.
                'traction_authority': False,
                'permit_active': False,
                'permit_remaining_ms': 0,
                'absolute_reasons': list(absolute),
                'packet': packet,
                'written': written,
                'live_tx': self.live_tx,
                'latched': self.latched,
                'auto_resume': False,
                'live_set_mode_sent': False,
                'live_disarm_sent': False,
                'decision': decision,
            }
            return self.last

        # Admitted short permit: suppress continuous STOP TX, emit UGVTRPRM01.
        remain_ms = self.permit_session.remaining_ms()
        if remain_ms <= 0:
            self.latched = True
            packet = pack_cutoff(CUTOFF, now_s=now_s, encoder=self.encoder)
            written = 0
            if self.live_tx:
                result = write_owner_fd(fd, packet, write=self.write)
                written = int(result or 0)
            self.published_bytes = written
            self.last = {
                **decision,
                'wire_name': b'UGVSTOPC1',
                'cutoff_value': CUTOFF,
                'traction_authority': False,
                'permit_active': False,
                'permit_remaining_ms': 0,
                'absolute_reasons': ['PERMIT_EXPIRED'],
                'packet': packet,
                'written': written,
                'live_tx': self.live_tx,
                'latched': True,
                'auto_resume': False,
                'live_set_mode_sent': False,
                'live_disarm_sent': False,
                'decision': {**decision, 'cutoff': True, 'reasons': ['PERMIT_EXPIRED']},
            }
            return self.last

        self.latched = False
        starting = self.permit_session.last_sent_at is None
        packet = pack_permit(
            remain_ms, now_s=(self.permit_session.session_id & 0xFFFFFFFF) / 1000,
            encoder=self.encoder, start=starting,
        )
        written = 0
        if self.live_tx:
            result = write_owner_fd(fd, packet, write=self.write)
            written = int(result or 0)
        self.published_bytes = written
        if written != len(packet):
            self.stop_permit('PERMIT_NOT_TRANSMITTED')
            return self.tick(fd, ctx)
        self.permit_session.note_transmitted()
        open_decision = {
            **decision,
            'cutoff': False,
            'reasons': [],
            'duty': decision.get('duty', 0.0),
            'request_hold': False,
            'request_disarm': False,
            'live_motion': 'PERMITTED',
        }
        self.last = {
            **open_decision,
            'wire_name': b'UGVTRST001' if starting else b'UGVTRPRM01',
            'cutoff_value': 0,
            'traction_authority': True,
            'permit_active': True,
            'permit_remaining_ms': remain_ms,
            'absolute_reasons': [],
            'packet': packet,
            'written': written,
            'live_tx': self.live_tx,
            'latched': False,
            'auto_resume': False,
            'live_set_mode_sent': False,
            'live_disarm_sent': False,
            'decision': open_decision,
            'permit': self.permit_session.status(),
        }
        return self.last
