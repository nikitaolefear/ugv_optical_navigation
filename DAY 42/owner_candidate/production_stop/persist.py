"""Persistent STOP cutoff install/readiness. Fail-closed. No motion admission.

`/run` markers are current-boot admission only. They are not permanent
readiness proof and they do not survive reboot.

Persistent records live under `/var/lib/ugv-day42-stop-cutoff/`. After reboot
a valid install record keeps cutoff installed and cutoff TX eligible. Traction
and motion stay blocked until a later explicit admission. Missing, stale, or
corrupt records stay fail-closed: traction blocked, no auto-resume.
"""
from __future__ import annotations

from pathlib import Path

try:
    from .wire import CutoffRefused
except ImportError:
    from wire import CutoffRefused

PERSIST_DIR = Path('/var/lib/ugv-day42-stop-cutoff')
INSTALL_RECORD_NAME = 'install-record'
READINESS_RECORD_NAME = 'readiness'
RUN_MARKER_DIR = Path('/run/ugv-day42-stop-cutoff')

INSTALL_BODY = (
    'STOP_CUTOFF_INSTALLED\n'
    'wire=UGVSTOPC1\n'
    'autoload=/APM/scripts/ugv_brake.lua\n'
    'cutoff_live_tx=1\n'
    'motion=BLOCKED\n'
    'traction=BLOCKED\n'
    'auto_resume=0\n'
)
READINESS_BODY = (
    'CUTOFF_INSTALLED_READY\n'
    'motion=BLOCKED\n'
    'traction=BLOCKED\n'
    'auto_resume=0\n'
    'live_motion=BLOCKED\n'
)


def persist_paths(persist_dir=None) -> tuple[Path, Path, Path]:
    root = Path(persist_dir) if persist_dir is not None else PERSIST_DIR
    return root, root / INSTALL_RECORD_NAME, root / READINESS_RECORD_NAME


def _regular_text(path: Path) -> str | None:
    try:
        if not path.is_file() or path.is_symlink():
            return None
        return path.read_text(encoding='utf-8')
    except OSError:
        return None


def run_markers_are_persistent_proof() -> bool:
    """`/run` never proves install persistence or motion readiness."""
    return False


def persistent_cutoff_installed(persist_dir=None) -> bool:
    """True only when both persistent records exist with the fail-closed body."""
    _root, install_path, readiness_path = persist_paths(persist_dir)
    install = _regular_text(install_path)
    readiness = _regular_text(readiness_path)
    if install != INSTALL_BODY or readiness != READINESS_BODY:
        return False
    if 'motion=BLOCKED' not in install or 'traction=BLOCKED' not in install:
        return False
    if 'auto_resume=0' not in install or 'auto_resume=0' not in readiness:
        return False
    return True


def persistent_motion_admitted(persist_dir=None) -> bool:
    """Persistent cutoff records never admit motion."""
    del persist_dir
    return False


def persistent_traction_blocked(persist_dir=None) -> bool:
    """Traction stays blocked after reboot until a later explicit admission."""
    del persist_dir
    return True


def write_persistent_install(persist_dir=None, *, install_admitted=False,
                             live_tx_admitted=False) -> dict:
    """Write persistent records only after both install and live-TX admissions.

    This records cutoff install. It does not admit motion, ARM, RELEASE, or
    STOP RESET.
    """
    if install_admitted is not True or live_tx_admitted is not True:
        raise CutoffRefused('PERSIST_ADMISSION_REQUIRED')
    root, install_path, readiness_path = persist_paths(persist_dir)
    root.mkdir(parents=True, exist_ok=True)
    install_path.write_text(INSTALL_BODY, encoding='utf-8')
    readiness_path.write_text(READINESS_BODY, encoding='utf-8')
    if not persistent_cutoff_installed(root):
        raise CutoffRefused('PERSIST_WRITE_FAILED')
    return persist_status(root)


def persist_status(persist_dir=None, *, run_install_marker=None,
                   run_live_tx_marker=None) -> dict:
    installed = persistent_cutoff_installed(persist_dir)
    run_install = Path(run_install_marker) if run_install_marker is not None else RUN_MARKER_DIR / 'install-admitted'
    run_live = Path(run_live_tx_marker) if run_live_tx_marker is not None else RUN_MARKER_DIR / 'live-tx-admitted'
    return {
        'persist_dir': str(persist_paths(persist_dir)[0]),
        'cutoff_installed': installed,
        'cutoff_ready': installed,
        'run_markers_persistent_proof': False,
        'run_install_marker_present': run_install.is_file(),
        'run_live_tx_marker_present': run_live.is_file(),
        'motion_admitted': False,
        'traction_blocked': True,
        'auto_resume': False,
        'live_motion': 'BLOCKED',
        'after_reboot_traction': 'BLOCKED_UNTIL_LATER_ADMISSION',
    }
