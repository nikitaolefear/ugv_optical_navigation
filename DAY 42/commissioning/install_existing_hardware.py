"""Offline DAY42 install with traction locked on existing hardware.

Calls the accepted first-motion installer, copies commissioning modules, and
writes TRACTION.lock. Does not SSH, ARM, RELEASE, or enable traction.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

from install_first_motion import InstallRefused, install as install_first_motion, rollback as rollback_first_motion  # noqa: E402
from commissioning.traction_lock import TractionLocked, refuse_enable, write_lock  # noqa: E402

COMMISSIONING_NAMES = (
    'lua_known_identity.py',
    'supervised_brake.py',
    'operating_modes.py',
    'traction_lock.py',
)


def install(target_root: Path, *, hold_runner: Path | None = None) -> dict:
    target_root = Path(target_root)
    journal = install_first_motion(target_root, hold_runner=hold_runner)
    payload = Path(journal['payload'])
    source_dir = Path(__file__).resolve().parent
    for name in COMMISSIONING_NAMES:
        source = source_dir / name
        if not source.is_file():
            raise InstallRefused('MISSING:' + name)
        shutil.copy2(source, payload / name)
    lock = write_lock(target_root)
    journal['traction_flag'] = False
    journal['traction_locked'] = True
    journal['live_motion'] = 'BLOCKED'
    journal['commissioning'] = 'EXISTING_HARDWARE'
    journal['lock'] = str(lock)
    (target_root / 'install-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def rollback(target_root: Path, *, hold_runner: Path | None = None) -> dict:
    target_root = Path(target_root)
    journal = rollback_first_motion(target_root, hold_runner=hold_runner)
    lock = target_root / 'TRACTION.lock'
    if lock.is_file():
        lock.unlink()
    journal['traction_locked'] = False
    journal['lock_removed'] = True
    (target_root / 'rollback-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def enable_traction(_target_root=None) -> None:
    refuse_enable()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'rollback', 'enable-traction'))
    parser.add_argument('--target-root', required=True)
    parser.add_argument('--hold-runner')
    parser.add_argument('--first-motion-traction', action='store_true',
                        help='Refused. Existing hardware keeps traction locked.')
    parser.add_argument('--enable-traction', action='store_true',
                        help='Refused. Existing hardware keeps traction locked.')
    args = parser.parse_args(argv)
    if args.first_motion_traction or args.enable_traction or args.action == 'enable-traction':
        print('TRACTION_LOCKED_EXISTING_HARDWARE', file=sys.stderr)
        return 2
    try:
        if args.action == 'install':
            result = install(Path(args.target_root), hold_runner=args.hold_runner)
        else:
            result = rollback(Path(args.target_root), hold_runner=args.hold_runner)
    except (InstallRefused, TractionLocked) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
