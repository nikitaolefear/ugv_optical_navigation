#!/usr/bin/env python3
"""Offline installer for integrated ExternalNav + SERVICE MODE hold_runner.

Updates only stop_latch_test/hold_runner.py. Does not change Lua, ExternalNav
payload modules, or VESC. Does not ARM, RELEASE, Motor Test, or enable TX live.
Requires a separate live admission before running on the Pi.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
CANDIDATE = (
    PACKAGE.parent / 'DAY 43' / 'drive_setup' / 'candidate' / 'live_hold_runner.py'
)
LIVE_DEFAULT = Path(
    '/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py'
)
UNIT = 'ugv-hmi.service'


class InstallRefused(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _require_candidate() -> str:
    if not CANDIDATE.is_file():
        raise InstallRefused('MISSING_CANDIDATE')
    text = CANDIDATE.read_text(encoding='utf-8')
    if "if args.isolated_brake_cycle != 'VESC_ISOLATED_WEB_MANUAL':" not in text:
        raise InstallRefused('SERVICE_ENTER_GUARD_MISSING')
    if 'web_manual_visodom_tx' not in text:
        raise InstallRefused('EXTERNALNAV_WEB_MANUAL_TX_MISSING')
    if "functional_brake_boot_id == 'current-hold-only'" not in text:
        raise InstallRefused('AUTOMATIC_HOLD_ONLY_MISSING')
    return sha256(CANDIDATE)


def install(live: Path, *, backup_root: Path | None = None) -> dict:
    digest = _require_candidate()
    live = Path(live)
    if not live.is_file():
        raise InstallRefused('LIVE_MISSING')
    before = sha256(live)
    root = Path(backup_root) if backup_root else Path(
        tempfile.mkdtemp(prefix='ugv-day44-extnav-svc.', dir='/var/lib')
    )
    root.mkdir(parents=True, exist_ok=True)
    backup = root / 'hold_runner.py.before'
    if backup.exists():
        raise InstallRefused('BACKUP_ALREADY_PRESENT')
    shutil.copy2(live, backup)
    if sha256(backup) != before:
        raise InstallRefused('BACKUP_SHA_MISMATCH')
    staged = live.with_suffix('.py.staged')
    shutil.copy2(CANDIDATE, staged)
    os.chown(staged, live.stat().st_uid, live.stat().st_gid)
    os.chmod(staged, live.stat().st_mode & 0o777)
    os.replace(staged, live)
    after = sha256(live)
    if after != digest:
        shutil.copy2(backup, live)
        raise InstallRefused('LIVE_SHA_MISMATCH_ROLLED_BACK')
    journal = {
        'state': 'INSTALLED',
        'live_install': True,
        'unit': UNIT,
        'before_sha256': before,
        'after_sha256': after,
        'candidate_sha256': digest,
        'backup': str(backup),
        'live': str(live),
        'service_enter_guard': True,
        'automatic_hold_only': True,
        'web_manual_visodom_tx': True,
        'live_tx_enabled': False,
        'note': 'Restart Owner separately after admission. Do not enable TX without admission.',
    }
    (root / 'install-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def rollback(backup_root: Path, *, live: Path = LIVE_DEFAULT) -> dict:
    backup_root = Path(backup_root)
    live = Path(live)
    backup = backup_root / 'hold_runner.py.before'
    if not backup.is_file():
        raise InstallRefused('BACKUP_MISSING')
    restored = sha256(backup)
    shutil.copy2(backup, live)
    if sha256(live) != restored:
        raise InstallRefused('ROLLBACK_SHA_MISMATCH')
    journal = {
        'state': 'ROLLED_BACK',
        'live_sha256': restored,
        'backup': str(backup),
        'live': str(live),
    }
    (backup_root / 'rollback-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def offline_stage(target_root: Path) -> dict:
    """Copy candidate + installer into an offline staging root. No live write."""
    digest = _require_candidate()
    target_root = Path(target_root)
    payload = target_root / 'payload'
    payload.mkdir(parents=True, exist_ok=True)
    dest = payload / 'hold_runner.py'
    shutil.copy2(CANDIDATE, dest)
    shutil.copy2(Path(__file__), target_root / 'install_externalnav_service_integration.py')
    journal = {
        'state': 'STAGED_OFFLINE',
        'live_install': False,
        'candidate_sha256': digest,
        'payload': str(dest),
        'service_enter_guard': True,
        'automatic_hold_only': True,
        'web_manual_visodom_tx': True,
        'awaiting_live_admission': True,
    }
    (target_root / 'stage-journal.json').write_text(
        json.dumps(journal, indent=2) + '\n', encoding='utf-8')
    return journal


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        'action', choices=('stage-offline', 'install', 'rollback'))
    parser.add_argument('--target-root', help='Offline staging root')
    parser.add_argument('--live', default=str(LIVE_DEFAULT))
    parser.add_argument('--backup-root')
    parser.add_argument(
        '--i-have-live-admission', action='store_true',
        help='Required for install/rollback on the Pi')
    args = parser.parse_args(argv)
    try:
        if args.action == 'stage-offline':
            if not args.target_root:
                raise InstallRefused('TARGET_ROOT_REQUIRED')
            result = offline_stage(Path(args.target_root))
        elif args.action == 'install':
            if not args.i_have_live_admission:
                raise InstallRefused('LIVE_ADMISSION_REQUIRED')
            result = install(Path(args.live), backup_root=args.backup_root)
        else:
            if not args.i_have_live_admission:
                raise InstallRefused('LIVE_ADMISSION_REQUIRED')
            if not args.backup_root:
                raise InstallRefused('BACKUP_ROOT_REQUIRED')
            result = rollback(Path(args.backup_root), live=Path(args.live))
    except InstallRefused as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
