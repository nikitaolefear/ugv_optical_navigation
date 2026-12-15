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
    from .persist import (
        PERSIST_DIR,
        persist_status,
        persistent_cutoff_installed,
        persistent_motion_admitted,
        run_markers_are_persistent_proof,
        write_persistent_install,
    )
    from .wire import CutoffRefused
except ImportError:
    from cutoff import evaluate_cutoff
    from owner_cutoff import OwnerStopCutoff
    from persist import (
        PERSIST_DIR,
        persist_status,
        persistent_cutoff_installed,
        persistent_motion_admitted,
        run_markers_are_persistent_proof,
        write_persistent_install,
    )
    from wire import CutoffRefused

HOLD_MODE = 4
INSTALL_MARKER = Path('/run/ugv-day42-stop-cutoff/install-admitted')
LIVE_TX_MARKER = Path('/run/ugv-day42-stop-cutoff/live-tx-admitted')
DEFAULT_LIVE_TX = False


def live_tx_allowed(*, install_admitted=False, live_tx_admitted=False,
                    install_marker=INSTALL_MARKER, live_tx_marker=LIVE_TX_MARKER,
                    persist_dir=PERSIST_DIR) -> bool:
    if DEFAULT_LIVE_TX:
        return False
    if persistent_cutoff_installed(persist_dir):
        return True
    if install_admitted is not True or live_tx_admitted is not True:
        return False
    if run_markers_are_persistent_proof():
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
        'rc_fresh': False,
        'telemetry_fresh': disarmed is not None,
        'movement_permission': False,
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
        self.persist_dir = PERSIST_DIR
        self.last = {}
        self.motion_admit = {}

    def enable_live_tx(self, *, install_admitted=False, live_tx_admitted=False,
                       install_marker=INSTALL_MARKER, live_tx_marker=LIVE_TX_MARKER,
                       persist_dir=PERSIST_DIR) -> None:
        if not live_tx_allowed(
            install_admitted=install_admitted,
            live_tx_admitted=live_tx_admitted,
            install_marker=install_marker,
            live_tx_marker=live_tx_marker,
            persist_dir=persist_dir,
        ):
            raise CutoffRefused('LIVE_TX_ADMISSION_REQUIRED')
        self.cutoff.live_tx = True
        self.persist_dir = persist_dir

    def tick(self, fd) -> dict:
        ctx = conservative_ctx(self.production, self.reader, self.inhibit_file)
        ctx['now_s'] = 0.0
        if self.reader is not None:
            try:
                ctx['now_s'] = float(self.reader.clock())
            except Exception:
                ctx['now_s'] = 0.0
        # Boot-bound motion admit may clear fail-closed unknowns for permit gate
        # only. Absolute STOP / inhibit / link-loss stay cut in OwnerStopCutoff.
        admit = getattr(self, 'motion_admit', None)
        if isinstance(admit, dict) and admit.get('traction_permit') is True:
            if admit.get('stop_latch') is False:
                ctx['stop_latch'] = False
            if admit.get('inhibit') is False:
                ctx['inhibit'] = False
            if admit.get('owner_fresh') is True:
                ctx['owner_fresh'] = True
            if admit.get('rc_fresh') is True:
                ctx['rc_fresh'] = True
            if admit.get('movement_permission') is True:
                ctx['movement_permission'] = True
            if admit.get('lease_fresh') is True:
                ctx['lease_fresh'] = True
            if admit.get('gpio17_fresh') is True:
                ctx['gpio17_fresh'] = True
            if admit.get('gpio17_released') is True:
                ctx['gpio17_released'] = True
            if admit.get('disarmed') is False:
                ctx['disarmed'] = False
            if admit.get('hold') is False:
                ctx['hold'] = False
            if admit.get('brake_apply_command') is False:
                ctx['brake_apply_command'] = False
            if admit.get('physical_cd_isolated') is True:
                ctx['physical_cd_isolated'] = True
            if admit.get('fault') is False:
                ctx['fault'] = False
            if admit.get('heartbeat_fresh') is True:
                ctx['heartbeat_fresh'] = True
            if admit.get('telemetry_fresh') is True:
                ctx['telemetry_fresh'] = True
            ctx['previous_cutoff'] = False
            ctx['explicit_reset'] = True
        self.last = self.cutoff.tick(fd, ctx)
        self.last['hook_live_tx'] = self.cutoff.live_tx
        # Preserve permit-opened decision from OwnerStopCutoff when active.
        if self.last.get('traction_authority') is not True:
            self.last['decision'] = evaluate_cutoff(ctx)
        self.last['persist'] = persist_status(self.persist_dir)
        self.last['motion_admitted'] = persistent_motion_admitted(self.persist_dir)
        self.last['traction_blocked'] = self.last.get('traction_authority') is not True
        return self.last

    def start_permit(self, *, duration_s: float, operator_command: bool = False,
                     motion_admit: dict | None = None) -> dict:
        if motion_admit is not None:
            self.motion_admit = dict(motion_admit)
        return self.cutoff.start_permit(
            duration_s=duration_s, operator_command=operator_command,
        )

    def stop_permit(self, reason: str = 'STOP') -> dict:
        return self.cutoff.stop_permit(reason)


def maybe_enable_live_tx(hook, *, install_marker=INSTALL_MARKER, live_tx_marker=LIVE_TX_MARKER,
                         persist_dir=PERSIST_DIR) -> bool:
    """Enable cutoff TX from persistent install, or from current-boot markers.

    Persistent records survive reboot and restore cutoff TX only. They never
    admit motion. `/run` markers are current-boot admission, not persistence
    proof. Missing both keeps live_tx false. Constructor still refuses
    live_tx=True. Traction stays blocked.
    """
    if hook is None:
        return False
    hook.persist_dir = persist_dir
    if getattr(getattr(hook, 'cutoff', None), 'live_tx', False) is True:
        return True
    persist_ok = persistent_cutoff_installed(persist_dir)
    markers_ok = live_tx_allowed(
        install_admitted=True,
        live_tx_admitted=True,
        install_marker=install_marker,
        live_tx_marker=live_tx_marker,
        persist_dir=persist_dir,
    )
    if not persist_ok and not markers_ok:
        return False
    try:
        hook.enable_live_tx(
            install_admitted=True,
            live_tx_admitted=True,
            install_marker=install_marker,
            live_tx_marker=live_tx_marker,
            persist_dir=persist_dir,
        )
    except Exception:
        return False
    return getattr(getattr(hook, 'cutoff', None), 'live_tx', False) is True


def persist_cutoff_install(hook=None, *, persist_dir=PERSIST_DIR,
                           install_admitted=False, live_tx_admitted=False) -> dict:
    """Record installed cutoff. Does not admit motion."""
    status = write_persistent_install(
        persist_dir,
        install_admitted=install_admitted,
        live_tx_admitted=live_tx_admitted,
    )
    if hook is not None:
        maybe_enable_live_tx(hook, persist_dir=persist_dir)
    status['motion_admitted'] = False
    status['traction_blocked'] = True
    return status

