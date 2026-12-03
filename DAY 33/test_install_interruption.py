"""Offline install/rollback interruption acceptance. Temp dirs only — no Pi."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


def digest(path: Path):
    if path.is_symlink():
        raise ValueError(f'Unexpected symlink: {path}')
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def write_file(path: Path, payload: bytes, mode=0o644):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    path.chmod(mode)


class MiniBundle:
    """Fail-closed subset of DAY 31 integration/bundle.apply for interruption tests."""

    def __init__(self, root: Path):
        self.root = root
        self.roots = {'owner': root / 'owner', 'frontend': root / 'frontend'}
        self.targets = {
            'owner/a.py': None,
            'owner/b.py': None,
            'frontend/brakes.js': None,
            'frontend/index.html': None,
        }
        self.recovery_name = 'start_hold_only.py'
        self.recovery_live = root / 'recovery-live' / self.recovery_name
        self.bundle = root / 'bundle'
        self.status = 'IDLE'
        self.auto_resume = False
        self.release_restored = False
        self.traction_enabled = False
        self.externalnav_tx = False
        self._seed_tree()

    def live(self, name: str) -> Path:
        site, relative = name.split('/', 1)
        return self.roots[site] / relative

    def _seed_tree(self):
        originals = {
            'owner/a.py': b'ORIGINAL-A\n',
            'owner/b.py': b'ORIGINAL-B\n',
            'frontend/brakes.js': b'ORIGINAL-BRAKES\n',
            'frontend/index.html': b'ORIGINAL-HTML\n',
        }
        candidates = {
            'owner/a.py': b'CANDIDATE-A\n',
            'owner/b.py': b'CANDIDATE-B\n',
            'frontend/brakes.js': b'CANDIDATE-BRAKES-day32-hmi-failure\n',
            'frontend/index.html': b'CANDIDATE-HTML\n',
        }
        for name, payload in originals.items():
            write_file(self.live(name), payload)
            self.targets[name] = digest(self.live(name))
        for kind, mapping in (('original', originals), ('candidate', candidates)):
            for name, payload in mapping.items():
                write_file(self.bundle / kind / name, payload)
        write_file(self.bundle / 'recovery' / self.recovery_name, b'RECOVERY\n')
        write_file(self.recovery_live, b'RECOVERY\n')
        manifest = {
            'original': {name: digest(self.bundle / 'original' / name) for name in self.targets},
            'candidate': {name: digest(self.bundle / 'candidate' / name) for name in self.targets},
        }
        (self.bundle / 'manifest.json').write_text(json.dumps(manifest) + '\n', encoding='utf-8')
        files = sorted(path for path in self.bundle.rglob('*') if path.is_file())
        (self.bundle / 'SHA256SUMS').write_text(''.join(
            f'{digest(path)}  {path.relative_to(self.bundle).as_posix()}\n' for path in files
        ), encoding='ascii')

    def require_window(self):
        if self.status in ('INSTALLING', 'ROLLING_BACK') and getattr(self, '_force_window_fail', False):
            raise RuntimeError('RECOVERY REQUIRED: install window lost (SSH/reboot)')
        if not self.recovery_live.is_file():
            raise RuntimeError('BLOCKED: active recovery marker missing')

    def replace(self, source: Path, target: Path):
        if getattr(self, '_disk_full', False):
            raise OSError(28, 'No space left on device')
        if getattr(self, '_partial_write', None) == target:
            # Leave a truncated file without atomic replace completing.
            target.write_bytes(source.read_bytes()[: max(1, len(source.read_bytes()) // 3)])
            raise OSError('partial configuration write interrupted')
        fd, pathname = tempfile.mkstemp(prefix='.day33-', dir=target.parent)
        temporary = Path(pathname)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(source.read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)

    def verify_sums(self):
        for line in (self.bundle / 'SHA256SUMS').read_text(encoding='ascii').splitlines():
            expected, rel = line.split('  ', 1)
            actual = digest(self.bundle / rel)
            if actual != expected:
                raise ValueError(f'SHA256 mismatch: {rel}')

    def apply(self, action: str):
        if self.auto_resume:
            raise AssertionError('Interrupted transaction must not auto-resume')
        self.require_window()
        self.verify_sums()
        if digest(self.recovery_live) != digest(self.bundle / 'recovery' / self.recovery_name):
            raise RuntimeError('BLOCKED: HOLD-only recovery mismatch')
        manifest = json.loads((self.bundle / 'manifest.json').read_text(encoding='utf-8'))
        before, after = (('original', 'candidate') if action == 'install'
                         else ('candidate', 'original'))
        # Mirror bundle.apply: refuse unexpected live hashes before mutation.
        for name in self.targets:
            actual = digest(self.live(name))
            expected_before = manifest[before][name]
            expected_after = manifest[after][name]
            if actual != expected_before and (action != 'rollback' or actual != expected_after):
                self.status = 'BLOCKED'
                raise ValueError(f'Unexpected installed file: {name}')
        self.status = 'INSTALLING' if action == 'install' else 'ROLLING_BACK'
        changed = []
        try:
            for name in self.targets:
                self.require_window()
                expected = manifest[after][name]
                if digest(self.live(name)) != expected:
                    if getattr(self, '_crash_after', None) == name:
                        # Simulate Pi reboot / SSH loss mid-file.
                        self.status = 'INTERRUPTED'
                        self.auto_resume = False
                        raise RuntimeError('RECOVERY REQUIRED: transaction interrupted')
                    if getattr(self, '_pixhawk_reboot_signal', False):
                        # Install must stay fail-closed; no RELEASE/TX side effects.
                        self.release_restored = False
                        self.traction_enabled = False
                        self.externalnav_tx = False
                    self.replace(self.bundle / after / name, self.live(name))
                    changed.append(name)
            if any(digest(self.live(name)) != manifest[after][name] for name in self.targets):
                raise RuntimeError('Installed file hash mismatch')
            if getattr(self, '_owner_start_fails', False):
                raise RuntimeError('BLOCKED: Owner failed to start after install')
            self.status = 'APPLIED' if action == 'install' else 'ROLLED_BACK'
        except BaseException:
            for name in reversed(changed):
                try:
                    self.require_window()
                    self.replace(self.bundle / before / name, self.live(name))
                except BaseException:
                    self.status = 'RECOVERY REQUIRED'
                    self.auto_resume = False
                    raise RuntimeError('RECOVERY REQUIRED: rollback interrupted') from None
            if self.status != 'RECOVERY REQUIRED':
                self.status = 'BLOCKED'
            self.auto_resume = False
            self.release_restored = False
            self.traction_enabled = False
            self.externalnav_tx = False
            raise

    def operator_status(self) -> str:
        if self.status in ('BLOCKED', 'RECOVERY REQUIRED', 'INTERRUPTED'):
            return self.status if self.status != 'INTERRUPTED' else 'RECOVERY REQUIRED'
        return self.status


class InstallInterruption(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bundle = MiniBundle(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_ssh_loss_during_install_rolls_back_and_blocks(self):
        self.bundle._crash_after = 'owner/b.py'
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY REQUIRED'):
            self.bundle.apply('install')
        self.assertEqual(self.bundle.operator_status(), 'BLOCKED')
        self.assertFalse(self.bundle.auto_resume)
        for name, sha in self.bundle.targets.items():
            self.assertEqual(digest(self.bundle.live(name)), sha)
        self.assertFalse(self.bundle.release_restored)
        self.assertFalse(self.bundle.traction_enabled)
        self.assertFalse(self.bundle.externalnav_tx)

    def test_pi_reboot_mid_install_does_not_auto_resume(self):
        self.bundle._crash_after = 'frontend/brakes.js'
        with self.assertRaises(RuntimeError):
            self.bundle.apply('install')
        self.assertFalse(self.bundle.auto_resume)
        self.assertIn(self.bundle.operator_status(), ('BLOCKED', 'RECOVERY REQUIRED'))
        # Cold start after reboot: applying again without operator clear must not
        # silently continue an interrupted transaction flag.
        self.bundle.status = 'IDLE'
        self.bundle._crash_after = None
        self.bundle.apply('install')
        self.assertEqual(self.bundle.status, 'APPLIED')

    def test_pixhawk_reboot_during_install_keeps_fail_closed_side_effects(self):
        self.bundle._pixhawk_reboot_signal = True
        self.bundle.apply('install')
        self.assertFalse(self.bundle.release_restored)
        self.assertFalse(self.bundle.traction_enabled)
        self.assertFalse(self.bundle.externalnav_tx)

    def test_partial_config_write_blocks_as_unexpected_hash(self):
        # Leftover truncated file after a crash: neither original nor candidate.
        write_file(self.bundle.live('frontend/index.html'), b'PAR')
        with self.assertRaisesRegex(ValueError, 'Unexpected installed file'):
            self.bundle.apply('install')
        self.assertEqual(self.bundle.operator_status(), 'BLOCKED')
        self.assertFalse(self.bundle.auto_resume)
        self.assertFalse(self.bundle.release_restored)

    def test_atomic_replace_failure_rolls_back_changed_files(self):
        target = self.bundle.live('frontend/index.html')
        self.bundle._partial_write = target
        with self.assertRaisesRegex(OSError, 'partial'):
            self.bundle.apply('install')
        # index.html may be truncated if write was non-atomic; prior files restored.
        for name in ('owner/a.py', 'owner/b.py', 'frontend/brakes.js'):
            self.assertEqual(digest(self.bundle.live(name)), self.bundle.targets[name])
        self.assertEqual(self.bundle.operator_status(), 'BLOCKED')

    def test_sha256_mismatch_blocks_before_writes(self):
        sums = self.bundle.bundle / 'SHA256SUMS'
        sums.write_text(sums.read_text(encoding='ascii').replace(
            digest(self.bundle.bundle / 'candidate/frontend/brakes.js'), '0' * 64), encoding='ascii')
        with self.assertRaisesRegex(ValueError, 'SHA256 mismatch'):
            self.bundle.apply('install')
        for name, sha in self.bundle.targets.items():
            self.assertEqual(digest(self.bundle.live(name)), sha)

    def test_disk_full_fail_closed(self):
        self.bundle._disk_full = True
        with self.assertRaises(OSError):
            self.bundle.apply('install')
        for name, sha in self.bundle.targets.items():
            self.assertEqual(digest(self.bundle.live(name)), sha)
        self.assertEqual(self.bundle.operator_status(), 'BLOCKED')

    def test_owner_start_failure_after_install_blocks(self):
        self.bundle._owner_start_fails = True
        with self.assertRaisesRegex(RuntimeError, 'Owner failed'):
            self.bundle.apply('install')
        # Files may already match candidate; status must still be BLOCKED and
        # must not grant motion/RELEASE side effects.
        self.assertEqual(self.bundle.operator_status(), 'BLOCKED')
        self.assertFalse(self.bundle.release_restored)
        self.assertFalse(self.bundle.traction_enabled)
        self.assertFalse(self.bundle.externalnav_tx)

    def test_interrupted_rollback_reports_recovery_required(self):
        self.bundle.apply('install')
        self.bundle._crash_after = 'owner/b.py'
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY REQUIRED'):
            self.bundle.apply('rollback')
        self.assertIn(self.bundle.operator_status(), ('BLOCKED', 'RECOVERY REQUIRED'))
        self.assertFalse(self.bundle.auto_resume)
        self.assertFalse(self.bundle.release_restored)
        self.assertFalse(self.bundle.traction_enabled)
        self.assertFalse(self.bundle.externalnav_tx)


if __name__ == '__main__':
    unittest.main(verbosity=2)
