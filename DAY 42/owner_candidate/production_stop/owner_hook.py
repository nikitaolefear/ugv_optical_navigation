"""Live Owner hook for STOP traction cutoff.

Default live_tx is false. A later admitted install may enable TX only after
both install admission and live-TX admission. This module never ARM, RELEASE,
STOP RESET, or opens a second serial port.
"""
from __future__ import annotations

from pathlib import Path

try:
    from .cutoff import evaluate_cutoff
    from .owner_cutoff import OwnerStopCutoff
    from .wire import CutoffRefused
except ImportError:
    from cutoff import evaluate_cutoff
    from owner_cutoff import OwnerStopCutoff
    from wire import CutoffRefused

HOLD_MODE = 4
INSTALL_MARKER = Path('/run/ugv-day42-stop-cutoff/install-admitted')
LIVE_TX_MARKER = Path('/run/ugv-day42-stop-cutoff/live-tx-admitted')
DEFAULT_LIVE_TX = False


def live_tx_allowed(*, install_admitted=False, live_tx_admitted=False,
                    install_marker=INSTALL_MARKER, live_tx_marker=LIVE_TX_MARKER) -> bool:
    if DEFAULT_LIVE_TX:
        return False
    if install_admitted is not True or live_tx_admitted is not True:
        return False
    return Path(install_marker).is_file() and Path(live_tx_marker).is_file()


def conservative_ctx(production=None, reader=None, inhibit_file=None) -> dict:
    """Unknown evidence stays CUTOFF. Duty stays 0."""
    stop_latch = True
    disarmed = None
    hold = None
    inhibit = True
    if production is not None:
        try:
            stop_latch = bool(production.core.snapshot().stop_latch)
        except Exception:
            stop_latch = True
    if reader is not None:
        heartbeat = None
        try:
            heartbeat = (reader.messages or {}).get('HEARTBEAT')
        except Exception:
            heartbeat = None
        if heartbeat is not None:
            disarmed = not bool(getattr(heartbeat, 'base_mode', 0) & 128)
            hold = getattr(heartbeat, 'custom_mode', None) == HOLD_MODE
    if inhibit_file:
        inhibit = Path(inhibit_file).is_file()
    return {
        'stop_latch': stop_latch,
        'gpio17_fresh': False,
        'gpio17_released': False,
        'inhibit': inhibit,
        'disarmed': disarmed,
        'hold': hold,
        'mode': HOLD_MODE if hold else None,
        'owner_fresh': True,
        'heartbeat_fresh': disarmed is not None,
        'lease_fresh': False,
        'fault': False,
        'brake_apply_command': True,
        'physical_cd_isolated': False,
        'steering': 0,
        'direction': 'HOLD',
        'duty': 0.0,
        'previous_cutoff': True,
        'explicit_reset': False,
        'auto_resume': False,
    }


class OwnerCutoffHook:
    def __init__(self, *, encoder=None, production=None, reader=None,
                 inhibit_file=None, live_tx=False):
        if live_tx is True:
            raise CutoffRefused('LIVE_TX_REQUIRES_LATER_ADMISSION')
        self.production = production
        self.reader = reader
        self.inhibit_file = inhibit_file
        self.cutoff = OwnerStopCutoff(encoder=encoder, live_tx=DEFAULT_LIVE_TX)
        self.last = {}

    def enable_live_tx(self, *, install_admitted=False, live_tx_admitted=False,
                       install_marker=INSTALL_MARKER, live_tx_marker=LIVE_TX_MARKER) -> None:
        if not live_tx_allowed(
            install_admitted=install_admitted,
            live_tx_admitted=live_tx_admitted,
            install_marker=install_marker,
            live_tx_marker=live_tx_marker,
        ):
            raise CutoffRefused('LIVE_TX_ADMISSION_REQUIRED')
        self.cutoff.live_tx = True

    def tick(self, fd) -> dict:
        ctx = conservative_ctx(self.production, self.reader, self.inhibit_file)
        ctx['now_s'] = 0.0
        if self.reader is not None:
            try:
                ctx['now_s'] = float(self.reader.clock())
            except Exception:
                ctx['now_s'] = 0.0
        self.last = self.cutoff.tick(fd, ctx)
        self.last['hook_live_tx'] = self.cutoff.live_tx
        self.last['decision'] = evaluate_cutoff(ctx)
        return self.last


def maybe_enable_live_tx(hook, *, install_marker=INSTALL_MARKER, live_tx_marker=LIVE_TX_MARKER) -> bool:
    """Enable cutoff TX only after both admitted markers exist.

    Missing markers keep live_tx false. This is the same OwnerCutoffHook,
    not a second mechanism. Constructor still refuses live_tx=True.
    """
    if hook is None:
        return False
    if getattr(getattr(hook, 'cutoff', None), 'live_tx', False) is True:
        return True
    if not live_tx_allowed(
        install_admitted=True,
        live_tx_admitted=True,
        install_marker=install_marker,
        live_tx_marker=live_tx_marker,
    ):
        return False
    try:
        hook.enable_live_tx(
            install_admitted=True,
            live_tx_admitted=True,
            install_marker=install_marker,
            live_tx_marker=live_tx_marker,
        )
    except Exception:
        return False
    return getattr(getattr(hook, 'cutoff', None), 'live_tx', False) is True

