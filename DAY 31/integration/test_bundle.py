"""Exercise the stage/install/rollback on private copies."""
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import bundle


def test_round_trip():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        roots = {}
        for name, original_root in bundle.ROOTS.items():
            roots[name] = root / name
            for key in bundle.TARGETS | bundle.DEPENDENCIES:
                site, relative = key.split('/', 1)
                if site == name and (original_root / relative).is_file():
                    target = roots[name] / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(original_root / relative, target)
        with patch.object(bundle, 'ROOTS', roots), patch.object(bundle, 'require_window'):
            package = root / 'bundle'
            bundle.stage(package)
            with patch.object(bundle, 'RECOVERY_FILES', {'start_hold_only.py': root / 'missing-launcher'}):
                try:
                    bundle.apply(package, 'install')
                except RuntimeError as exc:
                    assert 'Current HOLD-only recovery required' in str(exc)
                else:
                    raise AssertionError('Installation must require the recovery profile')
            recovery = {name: root / name for name in bundle.RECOVERY_FILES}
            for name, installed in recovery.items():
                shutil.copy2(package / 'recovery' / name, installed)
            recovery_patch = patch.object(bundle, 'RECOVERY_FILES', recovery)
            recovery_patch.start()
            recovery_hashes = {path: bundle.digest(path) for path in recovery.values()}

            def check_install():
                for name in bundle.TARGETS:
                    assert bundle.digest(bundle.live(name)) == bundle.digest(package / 'candidate' / name)

            replace = bundle.replace

            def fail_one(source, target):
                if source == package / 'candidate/frontend/auth/web_hmi/static/brakes.js':
                    raise OSError('simulated failed write')
                replace(source, target)

            with patch.object(bundle, 'replace', fail_one):
                try:
                    bundle.apply(package, 'install')
                except OSError as exc:
                    assert str(exc) == 'simulated failed write'
                else:
                    raise AssertionError('Expected failure')
            assert all(bundle.digest(bundle.live(name)) == sha for name, sha in bundle.TARGETS.items())
            # Simulate an interrupted install that left a mix of old and new files.
            for name in list(bundle.TARGETS)[:3]:
                replace(package / 'candidate' / name, bundle.live(name))
            bundle.apply(package, 'rollback')
            assert all(bundle.digest(bundle.live(name)) == sha for name, sha in bundle.TARGETS.items())
            bundle.apply(package, 'install')
            check_install()
            bundle.apply(package, 'rollback')
            assert all(bundle.digest(path) == sha for path, sha in recovery_hashes.items())
            recovery_patch.stop()
            assert all(bundle.digest(bundle.live(name)) == sha for name, sha in bundle.TARGETS.items())


if __name__ == '__main__':
    test_round_trip()
    print('Brake bundle failed-write recovery, install and rollback verified on copies')
