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


try:
    from .traction_permit import absolute_cut_reasons
except ImportError:
    from traction_permit import absolute_cut_reasons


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
    mode = None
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
            try:
                stamp, message = heartbeat
                age = reader.clock() - stamp
                if 0 <= age <= 1.5:
                    disarmed = not bool(message.base_mode & 128)
                    mode = message.custom_mode
                    hold = mode == HOLD_MODE
            except (AttributeError, TypeError, ValueError):
                pass
    if inhibit_file:
        inhibit = Path(inhibit_file).is_file()
    return {
        'stop_latch': stop_latch,
        'gpio17_fresh': False,
        'gpio17_released': False,
        'inhibit': inhibit,
        'disarmed': disarmed,
        'hold': hold,
        'mode': mode,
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

    def observe_gpio(self, contact, observed_at) -> None:
        self.gpio_sample = (contact, observed_at)
        if contact != 'RELEASED':
            self.cutoff.latch()

    def observe_sys_status(self, message, observed_at) -> None:
        bit = 1 << 16
        self.rc_sample = (observed_at, all(bool(value & bit) for value in (
            message.onboard_control_sensors_present,
            message.onboard_control_sensors_enabled,
            message.onboard_control_sensors_health,
        )))

    def drive_context(self) -> dict:
        ctx = conservative_ctx(self.production, self.reader, self.inhibit_file)
        ctx['now_s'] = 0.0
        if self.reader is not None:
            try:
                ctx['now_s'] = float(self.reader.clock())
            except Exception:
                ctx['now_s'] = 0.0
        gpio = getattr(self, 'gpio_sample', None)
        rc = getattr(self, 'rc_sample', None)
        if gpio is not None:
            ctx['gpio17_fresh'] = 0 <= ctx['now_s'] - gpio[1] <= 1.5
            ctx['gpio17_released'] = ctx['gpio17_fresh'] and gpio[0] == 'RELEASED'
        if rc is not None:
            ctx['rc_fresh'] = rc[1] and 0 <= ctx['now_s'] - rc[0] <= 1.5
        if getattr(self, 'drive_enabled', False) and self.production is not None:
            status = self.production.status(0, 'owner', 'drive-readiness')
            readiness = status.get('traction_readiness') or {}
            ctx['movement_permission'] = (
                ctx['mode'] == 15 and ctx['disarmed'] is False
                and status.get('native_elrs_interlock') == 'VERIFIED'
                and readiness.get('ready') is True
            )
            ctx['fault'] = getattr(self.production, 'storage_fault', None) is not False
        return ctx

    def tick(self, fd) -> dict:
        ctx = self.drive_context()
        self.last = self.cutoff.tick(fd, ctx)
        self.last['hook_live_tx'] = self.cutoff.live_tx
        # Preserve permit-opened decision from OwnerStopCutoff when active.
        if self.last.get('traction_authority') is not True:
            self.last['decision'] = evaluate_cutoff(ctx)
        self.last['persist'] = persist_status(self.persist_dir)
        self.last['motion_admitted'] = persistent_motion_admitted(self.persist_dir)
        self.last['traction_blocked'] = self.last.get('traction_authority') is not True
        return self.last

    def start_permit(self, *, operator_command: bool = False,
                     motion_admit: dict | None = None) -> dict:
        if motion_admit is not None:
            raise CutoffRefused('ADMISSION_CANNOT_OVERRIDE_LIVE_SIGNALS')
        if not getattr(self, 'drive_enabled', False):
            raise CutoffRefused('DRIVE_PROFILE_REQUIRED')
        blockers = absolute_cut_reasons(self.drive_context())
        if blockers:
            raise CutoffRefused(blockers[0])
        return self.cutoff.start_permit(
            operator_command=operator_command,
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

