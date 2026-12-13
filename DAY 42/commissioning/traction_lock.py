"""Existing-hardware traction lock. Motion stays blocked.

The lock file is written by the commissioning installer. Candidate hold_runner
refuses --first-motion-traction while the file exists. PWM, timers, and
operator one-shots do not clear it.
"""
from __future__ import annotations

from pathlib import Path

LOCK_NAME = 'TRACTION.lock'
LOCK_BODY = (
    'TRACTION_LOCKED_EXISTING_HARDWARE\n'
    'No brake position sensors. No SD reader. LIVE MOTION BLOCKED.\n'
)


class TractionLocked(RuntimeError):
    pass


def lock_path(target_root: Path) -> Path:
    return Path(target_root) / LOCK_NAME


def write_lock(target_root: Path) -> Path:
    path = lock_path(target_root)
    path.write_text(LOCK_BODY, encoding='utf-8')
    return path


def is_locked(target_root: Path | None = None) -> bool:
    """True when the commissioning lock is present, or by default for this package."""
    if target_root is None:
        return True
    return lock_path(target_root).is_file()


def commissioning_allows_traction() -> bool:
    return False


def refuse_enable() -> None:
    raise TractionLocked('TRACTION_LOCKED_EXISTING_HARDWARE')
