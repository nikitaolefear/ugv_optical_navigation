"""Offline installer and rollback for the DAY42 first-motion package.

Does not SSH, install on the Pi, ARM, RELEASE, or change the live HOLD-only
drop-in. The traction flag stays off. Live installation needs a later admission.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

STAGE_B_HOLD_RUNNER_SHA256 = 'ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488'
PACKAGE_ROOT = Path(__file__).resolve().parent
CANDIDATE_HOLD_RUNNER = PACKAGE_ROOT / 'package' / 'candidate' / 'hold_runner.py'
ORIGINAL_HOLD_RUNNER = PACKAGE_ROOT / 'package' / 'original' / 'hold_runner.py'
MODULES = PACKAGE_ROOT / 'first-motion'
MODULE_NAMES = (
    'auto_traction_command.lua',
    'brake_traction.py',
    'controlled_mission_state.py',
    'linear_traction_mission.py',
    'mission_package.json',
    'owner_loop.py',
    'owner_traction_transport.py',
    'owner_wiring.py',
    'profile_alignment.py',
    'ugv_auto_traction.lua',
)


class InstallRefused(RuntimeError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _require_file(path: Path, expected: str | None = None) -> str:
    if not path.is_file():
        raise InstallRefused('MISSING:' + str(path))
    actual = sha256(path)
    if expected is not None and actual != expected:
        raise InstallRefused('SHA_MISMATCH:' + path.name)
    return actual


def install(target_root: Path, *, hold_runner: Path | None = None) -> dict:
    target_root = Path(target_root)
    hold_runner = Path(hold_runner) if hold_runner else target_root / 'hold_runner.py'
    _require_file(ORIGINAL_HOLD_RUNNER, STAGE_B_HOLD_RUNNER_SHA256)
    _require_file(CANDIDATE_HOLD_RUNNER)
    current = _require_file(hold_runner, STAGE_B_HOLD_RUNNER_SHA256)
    backup_dir = target_root / 'backup'
    payload_dir = target_root / 'payload'
    backup_dir.mkdir(parents=True, exist_ok=True)
    payload_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / 'hold_runner.py'
    if backup.exists():
        raise InstallRefused('BACKUP_ALREADY_PRESENT')
    shutil.copy2(hold_runner, backup)
    if sha256(backup) != current:
        raise InstallRefused('BACKUP_SHA_MISMATCH')
    for name in MODULE_NAMES:
        source = MODULES / name
        _require_file(source)
        shutil.copy2(source, payload_dir / name)
    shutil.copy2(CANDIDATE_HOLD_RUNNER, hold_runner)
    journal = {
        'state': 'INSTALLED_OFFLINE',
        'live_install': False,
        'traction_flag': False,
        'hold_runner_before': current,
        'hold_runner_after': sha256(hold_runner),
        'backup': str(backup),
        'payload': str(payload_dir),
    }
    (target_root / 'install-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def rollback(target_root: Path, *, hold_runner: Path | None = None) -> dict:
    target_root = Path(target_root)
    hold_runner = Path(hold_runner) if hold_runner else target_root / 'hold_runner.py'
    backup = target_root / 'backup' / 'hold_runner.py'
    _require_file(backup, STAGE_B_HOLD_RUNNER_SHA256)
    shutil.copy2(backup, hold_runner)
    restored = sha256(hold_runner)
    if restored != STAGE_B_HOLD_RUNNER_SHA256:
        raise InstallRefused('ROLLBACK_SHA_MISMATCH')
    payload_dir = target_root / 'payload'
    if payload_dir.is_dir():
        shutil.rmtree(payload_dir)
    journal = {
        'state': 'ROLLED_BACK_OFFLINE',
        'live_install': False,
        'hold_runner_after': restored,
        'inhibit_kept': True,
    }
    (target_root / 'rollback-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'rollback'))
    parser.add_argument('--target-root', required=True)
    parser.add_argument('--hold-runner')
    args = parser.parse_args(argv)
    try:
        if args.action == 'install':
            result = install(Path(args.target_root), hold_runner=args.hold_runner)
        else:
            result = rollback(Path(args.target_root), hold_runner=args.hold_runner)
    except InstallRefused as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
