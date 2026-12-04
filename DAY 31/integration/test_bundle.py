"""Exercise the stage/install/rollback on private copies."""
import importlib.util
from pathlib import Path
import subprocess
import shutil
import tempfile
from contextlib import redirect_stderr
from io import StringIO
from unittest import TestCase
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
            assertions = TestCase()
            candidate_js = package / 'candidate/frontend/auth/web_hmi/static/brakes.js'
            original_bytes = candidate_js.read_bytes()
            candidate_js.write_bytes(b'corrupt package')
            with assertions.assertRaises(subprocess.CalledProcessError):
                bundle.apply(package, 'install')
            assert all(bundle.digest(bundle.live(name)) == sha for name, sha in bundle.TARGETS.items())
            candidate_js.write_bytes(original_bytes)

            target = bundle.live('frontend/auth/web_hmi/static/brakes.js')
            original_bytes = target.read_bytes()
            target.write_bytes(b'truncated configuration')
            for action in ('install', 'rollback'):
                with patch.object(bundle, 'replace') as mutation:
                    with assertions.assertRaisesRegex(ValueError, 'Unexpected installed file'):
                        bundle.apply(package, action)
                    mutation.assert_not_called()
            target.write_bytes(original_bytes)

            bundle.apply(package, 'install')
            check_install()
            launcher_spec = importlib.util.spec_from_file_location(
                'staged_launcher', package / 'recovery/start_hold_only.py')
            launcher = importlib.util.module_from_spec(launcher_spec)
            launcher_spec.loader.exec_module(launcher)
            boot_id = root / 'boot_id'
            boot_id.write_text('1ac72003-e75a-413b-8dfe-065d6ddb1abd\n')
            with patch.object(launcher, 'BOOT_ID', boot_id), \
                    patch.object(launcher, 'check_inhibit'), \
                    patch.object(launcher.os, 'execv', side_effect=OSError('mock Owner startup failure')) as execute, \
                    patch('sys.argv', ['launcher', '1001', '1002']), redirect_stderr(StringIO()):
                with assertions.assertRaises(SystemExit) as failure:
                    launcher.main()
                assert failure.exception.code == 1
            execute.assert_called_once()
            _, command = execute.call_args.args
            assert '--brake-hold-only' in command and '--externalnav-observe-only' in command
            assert '--externalnav-tx' not in command and '--web-arm-boot-id' not in command
            check_install()

            names = list(bundle.TARGETS)
            outage = False

            def lose_window():
                if outage:
                    raise RuntimeError('simulated window loss')

            def interrupt_rollback(source, target):
                nonlocal outage
                replace(source, target)
                outage = True

            with patch.object(bundle, 'require_window', lose_window), \
                    patch.object(bundle, 'replace', interrupt_rollback):
                with assertions.assertRaisesRegex(RuntimeError, 'simulated window loss'):
                    bundle.apply(package, 'rollback')
            assert bundle.digest(bundle.live(names[0])) == bundle.TARGETS[names[0]]
            assert all(bundle.digest(bundle.live(name)) == bundle.digest(package / 'candidate' / name)
                       for name in names[1:])
            with patch.object(bundle, 'replace') as mutation:
                with assertions.assertRaisesRegex(ValueError, 'Unexpected installed file'):
                    bundle.apply(package, 'install')
                mutation.assert_not_called()
            bundle.apply(package, 'rollback')
            assert all(bundle.digest(path) == sha for path, sha in recovery_hashes.items())
            recovery_patch.stop()
            assert all(bundle.digest(bundle.live(name)) == sha for name, sha in bundle.TARGETS.items())


if __name__ == '__main__':
    test_round_trip()
    print('Stage B install, SHA rejection, Owner failure and interrupted rollback verified on copies')
