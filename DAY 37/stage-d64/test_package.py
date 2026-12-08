"""Package integrity and payload import checks. This does not install or roll back."""
from __future__ import annotations

import ast
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BUNDLE = HERE / 'bundle'
PY = Path(sys.executable)
PINS = {
    'original/frontend/auth/web_hmi/app.py':
        '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b',
    'original/frontend/auth/web_hmi/templates/index.html':
        '84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da',
    'original/owner/owner/stop_latch_test/hold_runner.py':
        'ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488',
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PackageTests(unittest.TestCase):
    def test_sums_pins_and_line_endings(self):
        sums = (BUNDLE / 'SHA256SUMS').read_text(encoding='utf-8')
        self.assertNotIn('\r', sums)
        lines = [line for line in sums.split('\n') if line]
        self.assertEqual(len(lines), 36)
        for line in lines:
            digest, name = line.split('  ', 1)
            path = BUNDLE / name
            self.assertTrue(path.is_file(), name)
            self.assertEqual(_sha(path), digest, name)
            self.assertNotIn(b'\r\n', path.read_bytes(), name)
        for name, digest in PINS.items():
            self.assertEqual(_sha(BUNDLE / name), digest)
        record = (HERE / 'PACKAGE-SHA256.txt').read_text(encoding='utf-8')
        archive = HERE / 'ugv-stage-cd-d64.zip'
        self.assertIn(f'size={archive.stat().st_size}', record)
        self.assertIn(f'sha256={_sha(archive)}', record)
        with zipfile.ZipFile(archive) as zf:
            names = zf.namelist()
            self.assertEqual(len(names), 37)
            self.assertNotIn('\\', ''.join(names))
            self.assertIn('SHA256SUMS', names)
            self.assertIn('bundle.py', names)

    def test_manifest_matches_installer_and_sources(self):
        import json
        manifest = json.loads((BUNDLE / 'manifest.json').read_text(encoding='utf-8'))
        tree = ast.parse((BUNDLE / 'bundle.py').read_text(encoding='utf-8'))
        tables = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                if node.targets[0].id in ('TARGETS', 'DEPENDENCIES'):
                    tables[node.targets[0].id] = ast.literal_eval(node.value)
        self.assertEqual(tables['TARGETS'], manifest['original'])
        self.assertEqual(tables['DEPENDENCIES'], manifest['dependencies'])
        self.assertEqual(set(manifest['candidate']), set(manifest['original']))
        self.assertFalse(set(tables['DEPENDENCIES']) & set(tables['TARGETS']))
        self.assertEqual(len(tables['TARGETS']), 26)
        self.assertEqual(len(tables['DEPENDENCIES']), 12)
        for name, digest in manifest['candidate'].items():
            self.assertEqual(_sha(BUNDLE / 'candidate' / name), digest)
        source = (BUNDLE / 'bundle.py').read_text(encoding='utf-8')
        for gate in (
            "os.geteuid() != 0",
            '/run/ugv-disarm-policy/inhibit',
            'systemctl',
            'ActiveState',
            'inactive',
            'sha256sum',
            '--strict',
            'Unexpected installed file',
            'Bundle mismatch',
        ):
            self.assertIn(gate, source)
        apply = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'apply')
        names = []
        for node in apply.body:
            call = node.value if isinstance(node, ast.Expr) else None
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name):
                names.append(call.func.id)
        self.assertEqual(names[0], 'require_window')

    def test_no_demo_tests_or_pose_readout(self):
        names = [path.relative_to(BUNDLE).as_posix() for path in BUNDLE.rglob('*') if path.is_file()]
        for name in names:
            lowered = name.lower()
            self.assertNotIn('test_', lowered)
            self.assertNotIn('demo_app', lowered)
            self.assertNotIn('.png', lowered)
            self.assertNotIn('screenshot', lowered)
        section = (BUNDLE / 'candidate/frontend/auth/web_hmi/templates/mission_section.html').read_text(encoding='utf-8').lower()
        for word in ('yaw', 'duty', 'aruco', 'mavlink', 'ekf'):
            self.assertNotIn(word, section)

    def test_payload_imports_do_not_start_a_mission(self):
        frontend = r'''
import sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root / "DAY 36" / "stage-d4"))
import hmi_mission
from mission_backend import MockBrakeSink, MockMotionSink
from linear_controller import VESC_DUTY_LIMIT
assert VESC_DUTY_LIMIT == 0.02
assert MockMotionSink.__name__ == "MockMotionSink"
assert MockBrakeSink.__name__ == "MockBrakeSink"
assert "yaw" in hmi_mission.REJECTED_BODY
print("frontend-ok")
'''
        owner = r'''
import sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root / "DAY 37" / "stage-d63"))
from mission_owner_hook import attach_existing_owner_runtime
class Owner:
    def __init__(self):
        self.stop_latch = False
        self.movement_allowed = False
        self.mission_backend = None
    def inhibit_blocked(self):
        return True
class Tel:
    state = "READING"
    messages = {}
    started = 0
    def start(self):
        self.started += 1
        raise AssertionError("telemetry start")
class Opt:
    calls = []
    def snapshot(self):
        return {"tx_enabled": False, "sent": 0, "pose_fresh": False, "reason": "NO_CURRENT_VALID_POSE"}
    def route_pose(self):
        return None
    def tick(self, *_args):
        raise AssertionError("optical tick")
    def start(self):
        raise AssertionError("optical start")
owner, tel, opt = Owner(), Tel(), Opt()
runtime = attach_existing_owner_runtime(owner, tel, opt)
assert runtime is not None and runtime.cycles == 0
assert runtime.mission.real_output_enabled is False
assert runtime.mission.backend.state.value == "inactive"
assert type(runtime.mission.backend.sink).__name__ == "MockMotionSink"
assert type(runtime.mission.backend.brakes).__name__ == "MockBrakeSink"
assert tel.started == 0
assert attach_existing_owner_runtime(owner, tel, None) is None
try:
    attach_existing_owner_runtime(owner, tel, opt)
except RuntimeError:
    pass
else:
    raise SystemExit("second runtime accepted")
print("owner-ok")
'''
        for label, script, root in (
            ('frontend', frontend, BUNDLE / 'candidate' / 'frontend'),
            ('owner', owner, BUNDLE / 'candidate' / 'owner'),
        ):
            with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False, encoding='utf-8') as handle:
                handle.write(script)
                script_path = handle.name
            env = dict(os.environ)
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            completed = subprocess.run(
                [str(PY), script_path, str(root)], capture_output=True, text=True, env=env,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertIn(f'{label}-ok', completed.stdout)

    def test_rebuild_matches_sealed_bundle(self):
        sys.path.insert(0, str(HERE))
        import assemble_package
        with tempfile.TemporaryDirectory() as tmp:
            built = Path(tmp) / 'bundle'
            assemble_package.build(built)
            sealed = {path.relative_to(BUNDLE).as_posix(): _sha(path) for path in BUNDLE.rglob('*') if path.is_file()}
            fresh = {path.relative_to(built).as_posix(): _sha(path) for path in built.rglob('*') if path.is_file()}
            self.assertEqual(fresh, sealed)


if __name__ == '__main__':
    unittest.main()
