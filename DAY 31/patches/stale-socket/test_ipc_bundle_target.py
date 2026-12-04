"""Install/rollback coverage for owner/disarm_control/ipc.py Stage B target."""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
REPO = next(parent for parent in HERE.parents if (parent / 'DAY 33' / 'STAGE-B-SHA256SUMS').is_file())
sys.path.insert(0, str(REPO / 'DAY 31' / 'integration'))
import bundle  # noqa: E402

BASELINE = 'f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9'
FIXED = 'c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf'
IPC_NAME = 'owner/disarm_control/ipc.py'


class IpcBundleTargetTests(unittest.TestCase):
    def test_targets_include_ipc_and_baseline_hash(self):
        self.assertEqual(bundle.TARGETS[IPC_NAME], BASELINE)
        self.assertNotIn(IPC_NAME, bundle.DEPENDENCIES)

    def test_fixed_and_baseline_digests(self):
        self.assertEqual(bundle.digest(bundle.STALE_SOCKET / 'ipc.py'), FIXED)
        self.assertEqual(bundle.digest(bundle.STALE_SOCKET / 'ipc.baseline.py'), BASELINE)

    def test_manifest_pin_lists_ipc(self):
        manifest = json.loads((REPO / 'DAY 33' / 'FILE-MANIFEST.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['original'][IPC_NAME], BASELINE)
        self.assertEqual(manifest['candidate'][IPC_NAME], FIXED)
        self.assertEqual(manifest['original'], bundle.TARGETS)

    def test_sums_pin_lists_ipc_and_updated_bundle(self):
        path = REPO / 'DAY 33' / 'STAGE-B-SHA256SUMS'
        entries = {}
        for line in path.read_text(encoding='utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            entries[relative.replace('\\', '/')] = digest
        self.assertEqual(entries['original/owner/disarm_control/ipc.py'], BASELINE)
        self.assertEqual(entries['candidate/owner/disarm_control/ipc.py'], FIXED)
        self.assertEqual(entries['bundle.py'], bundle.digest(REPO / 'DAY 31' / 'integration' / 'bundle.py'))
        self.assertEqual(entries['manifest.json'],
                         bundle.digest(REPO / 'DAY 33' / 'FILE-MANIFEST.json'))
        self.assertEqual(len(entries), 35)

    def test_install_rollback_ipc_only(self):
        targets = {IPC_NAME: BASELINE}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            owner_root = root / 'owner'
            ipc_live = owner_root / 'disarm_control' / 'ipc.py'
            ipc_live.parent.mkdir(parents=True)
            shutil.copyfile(bundle.STALE_SOCKET / 'ipc.baseline.py', ipc_live)
            (owner_root / 'production_stop').mkdir(parents=True)
            (owner_root / 'production_stop' / 'owner_bridge.py').write_bytes(b'bridge\n')

            package = root / 'bundle'
            for kind, source in (('original', 'ipc.baseline.py'), ('candidate', 'ipc.py')):
                path = package / kind / 'owner' / 'disarm_control' / 'ipc.py'
                path.parent.mkdir(parents=True)
                shutil.copyfile(bundle.STALE_SOCKET / source, path)

            recovery_dir = package / 'recovery'
            recovery_dir.mkdir()
            recovery_installed = {}
            for name in ('start_hold_only.py', 'zzzz-day30-4e59f5a.conf'):
                (recovery_dir / name).write_text(f'recovery-{name}\n', encoding='utf-8')
                installed = root / name
                shutil.copyfile(recovery_dir / name, installed)
                recovery_installed[name] = installed

            manifest = {
                'original': {IPC_NAME: BASELINE},
                'candidate': {IPC_NAME: FIXED},
            }
            (package / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
            files = sorted(path for path in package.rglob('*') if path.is_file())
            (package / 'SHA256SUMS').write_text(
                ''.join(
                    f'{bundle.digest(path)}  {path.relative_to(package).as_posix()}\n'
                    for path in files),
                encoding='utf-8')

            roots = {'owner': owner_root, 'frontend': root / 'frontend'}

            def check_sums(cmd, **kwargs):
                if cmd[:1] == ['sha256sum'] or (cmd and cmd[0] == 'sha256sum'):
                    class Result:
                        returncode = 0
                    return Result()
                raise AssertionError(f'unexpected command: {cmd}')

            def replace_windows_safe(source, target):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())

            with patch.object(bundle, 'ROOTS', roots), \
                    patch.object(bundle, 'require_window'), \
                    patch.object(bundle, 'RECOVERY_FILES', recovery_installed), \
                    patch.object(bundle, 'TARGETS', targets), \
                    patch.object(bundle, 'DEPENDENCIES', {}), \
                    patch.object(bundle.subprocess, 'run', check_sums), \
                    patch.object(bundle, 'replace', replace_windows_safe):
                self.assertEqual(bundle.digest(ipc_live), BASELINE)
                bundle.apply(package, 'install')
                self.assertEqual(bundle.digest(ipc_live), FIXED)
                bundle.apply(package, 'rollback')
                self.assertEqual(bundle.digest(ipc_live), BASELINE)


if __name__ == '__main__':
    unittest.main()
