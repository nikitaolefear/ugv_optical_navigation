"""Seal the D6.10 Stage C/D bundle from the D6.3 candidate and its runtime imports.

The installer in the bundle only installs and rolls back. This script does not
run it and does not talk to the rover. It does not rewrite the sealed D6.4 or D6.8 archives.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
D63 = ROOT / 'DAY 37' / 'stage-d63'
D610 = ROOT / 'DAY 37' / 'stage-d610'
ENGINE_COMMIT = '0783e1ff376c2b4dcc3fb4061aeecc60c79cee0c'
ENGINE_BLOB = 'hold_only_reconnect/package/disarm_control/engine.py'
LEDGER_BLOB = 'hold_only_reconnect/package/disarm_control/ledger_policy.py'
ENGINE_SHA = 'fd0ff128852f509ff7b12310887fbfe49dabd094d6a4f5650e53d7ee244920ee'
LEDGER_SHA = '4e84131ef9c0bbafcfe99859da6a3b59f28b47d95d9bd93af4bcf2b6b41bb33e'

PIN_APP = '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b'
PIN_INDEX = '84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da'
PIN_HOLD = 'ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488'
ARCHIVE_SHA = 'cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf'

PIN_APP_JS = '640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf'
PIN_BRAKES = '454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99'
DEPENDENCIES = {
    'frontend/auth/web_hmi/telemetry_bridge.py':
        'c0d42266fb63ba1684b0bf780b70da4803a4c546be5e150882e43934ccffce12',
    'frontend/disarm_control/gateway.py':
        'acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc',
    'frontend/disarm_control/ipc.py':
        '3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25',
    'owner/disarm_control/ipc.py':
        'c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf',
    'owner/owner/web_hmi/fc_boot_guard.py':
        'f6630fcbd5d150acd7b1a38a29ad5634b0fb7d1d2d757933b52861f1b691acf2',
    'owner/owner/web_hmi/pixhawk_telemetry.py':
        '4466012cde00d879b486e522b21045380541d75b4151067796b431fb8eec5b71',
    'owner/production_stop/bench_brake_link.py':
        '1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af',
    'owner/production_stop/brake_link.py':
        '19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae',
    'owner/production_stop/control_authority.py':
        '22ab653978888c99bc0286fabec801f4ff3a581bebcb92a775b8e794d03139bb',
    'owner/production_stop/owner_bridge.py':
        'b9135d9d6448feb079bd8179de6c3a6aa48a6953c4875cfb766de4860c6accdd',
    'owner/production_stop/web_manual_link.py':
        '329f8e4d842b1906e22f4cd3a66bdc6ee89ef726a026eec81300b6029955b9b1',
}

FC_SOURCE = 'DAY 32/patches/fc-reboot-safety/fc_boot_guard.py'
CA_SOURCE = 'DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py'
FC_INSTALL = (
    'DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/'
    'DAY 32/patches/fc-reboot-safety/fc_boot_guard.py'
)
CA_INSTALL = (
    'DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/'
    'DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py'
)

SHARED = (
    ('DAY 36/stage-d3/owner_mission.py', 'DAY 36/stage-d3/owner_mission.py'),
    ('DAY 36/stage-c1/mission_backend.py', 'DAY 36/stage-c1/mission_backend.py'),
    ('DAY 36/stage-d1/velocity_stationary.py', 'DAY 36/stage-d1/velocity_stationary.py'),
    ('DAY 36/stage-c2/odometry_twist.py', 'DAY 36/stage-c2/odometry_twist.py'),
    ('DAY 34/patches/linear-motion/linear_controller.py', 'DAY 34/patches/linear-motion/linear_controller.py'),
    ('DAY 34/prep/along_track.py', 'DAY 34/prep/along_track.py'),
    ('pose_transform_2d.py', 'pose_transform_2d.py'),
    (FC_SOURCE, FC_INSTALL),
    (CA_SOURCE, CA_INSTALL),
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(commit: str, path: str, expected: str) -> bytes:
    data = subprocess.check_output(['git', 'cat-file', 'blob', f'{commit}:{path}'], cwd=ROOT)
    data = _lf(data, path)
    if _sha(data) != expected:
        raise RuntimeError(f'Authoritative blob mismatch: {path}')
    return data


def _lf(data: bytes, label: str) -> bytes:
    if b'\r' in data:
        raise RuntimeError(f'CR is not allowed in {label}')
    return data


def _load_restore():
    spec = importlib.util.spec_from_file_location('d63_exact', D63 / 'test_exact_baseline.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _py(mapping) -> str:
    lines = ['{']
    for key in sorted(mapping):
        value = mapping[key]
        literal = 'None' if value is None else repr(value)
        lines.append(f'    {key!r}: {literal},')
    lines.append('}')
    return '\n'.join(lines)


def _records(restore):
    records = []

    def add(key, before, data, source):
        data = _lf(data, key)
        records.append({'key': key, 'before': before, 'data': data, 'source': source})

    app = (D63 / 'candidate/web_hmi/app.py').read_text(encoding='utf-8')
    index = (D63 / 'candidate/web_hmi/templates/index.html').read_text(encoding='utf-8')
    hold = (D63 / 'candidate/owner/stop_latch_test/hold_runner.py').read_text(encoding='utf-8')
    restored = {
        'frontend/auth/web_hmi/app.py': restore._restore_app(app).encode('utf-8'),
        'frontend/auth/web_hmi/templates/index.html': restore._restore_index(index).encode('utf-8'),
        'owner/owner/stop_latch_test/hold_runner.py': restore._restore_hold(hold).encode('utf-8'),
    }
    pins = {
        'frontend/auth/web_hmi/app.py': PIN_APP,
        'frontend/auth/web_hmi/templates/index.html': PIN_INDEX,
        'owner/owner/stop_latch_test/hold_runner.py': PIN_HOLD,
    }
    for key, before in pins.items():
        if _sha(restored[key]) != before:
            raise RuntimeError(f'Stage B pin mismatch: {key}')
    add('frontend/auth/web_hmi/app.py', PIN_APP, Path(D63 / 'candidate/web_hmi/app.py').read_bytes(),
        'DAY 37/stage-d63/candidate/web_hmi/app.py')
    add('frontend/auth/web_hmi/templates/index.html', PIN_INDEX,
        (D63 / 'candidate/web_hmi/templates/index.html').read_bytes(),
        'DAY 37/stage-d63/candidate/web_hmi/templates/index.html')
    add('owner/owner/stop_latch_test/hold_runner.py', PIN_HOLD,
        (D63 / 'candidate/owner/stop_latch_test/hold_runner.py').read_bytes(),
        'DAY 37/stage-d63/candidate/owner/stop_latch_test/hold_runner.py')
    add('frontend/auth/web_hmi/templates/mission_section.html', None,
        (D63 / 'candidate/web_hmi/templates/mission_section.html').read_bytes(),
        'DAY 37/stage-d63/candidate/web_hmi/templates/mission_section.html')
    app_js_before = (D610 / 'hmi' / 'app.stage-b.js').read_bytes()
    brakes_before = (D610 / 'hmi' / 'brakes.stage-b.js').read_bytes()
    if _sha(app_js_before) != PIN_APP_JS or _sha(brakes_before) != PIN_BRAKES:
        raise RuntimeError('Stage B HMI pin mismatch')
    restored['frontend/auth/web_hmi/static/app.js'] = app_js_before
    restored['frontend/auth/web_hmi/static/brakes.js'] = brakes_before
    add('frontend/auth/web_hmi/static/app.js', PIN_APP_JS,
        (D610 / 'hmi' / 'app.js').read_bytes(), 'DAY 37/stage-d610/hmi/app.js')
    add('frontend/auth/web_hmi/static/brakes.js', PIN_BRAKES,
        (D610 / 'hmi' / 'brakes.js').read_bytes(), 'DAY 37/stage-d610/hmi/brakes.js')
    add('frontend/auth/web_hmi/static/disarm.js', None,
        (HERE / 'hmi' / 'disarm.js').read_bytes(), 'DAY 38/stage-d612/hmi/disarm.js')
    engine = _git(ENGINE_COMMIT, ENGINE_BLOB, ENGINE_SHA)
    ledger = _git(ENGINE_COMMIT, LEDGER_BLOB, LEDGER_SHA)
    for site in ('frontend', 'owner'):
        add(f'{site}/disarm_control/engine.py', None, engine,
            f'{ENGINE_COMMIT}:{ENGINE_BLOB}')
        add(f'{site}/disarm_control/ledger_policy.py', None, ledger,
            f'{ENGINE_COMMIT}:{LEDGER_BLOB}')
    add('frontend/auth/web_hmi/static/mission_hmi.js', None,

        (D63 / 'candidate/web_hmi/static/mission_hmi.js').read_bytes(),
        'DAY 37/stage-d63/candidate/web_hmi/static/mission_hmi.js')
    add('frontend/DAY 36/stage-d4/hmi_mission.py', None,
        (ROOT / 'DAY 36/stage-d4/hmi_mission.py').read_bytes(), 'DAY 36/stage-d4/hmi_mission.py')
    add('owner/DAY 37/stage-d63/mission_owner_hook.py', None,
        (D63 / 'mission_owner_hook.py').read_bytes(), 'DAY 37/stage-d63/mission_owner_hook.py')
    add('owner/DAY 36/stage-d6/owner_runtime.py', None,
        (ROOT / 'DAY 36/stage-d6/owner_runtime.py').read_bytes(), 'DAY 36/stage-d6/owner_runtime.py')
    for source, relative in SHARED:
        data = (ROOT / source).read_bytes()
        add(f'frontend/{relative}', None, data, source)
        add(f'owner/{relative}', None, data, source)
    originals = {
        'frontend/auth/web_hmi/app.py': restored['frontend/auth/web_hmi/app.py'],
        'frontend/auth/web_hmi/templates/index.html': restored['frontend/auth/web_hmi/templates/index.html'],
        'owner/owner/stop_latch_test/hold_runner.py': restored['owner/owner/stop_latch_test/hold_runner.py'],
        'frontend/auth/web_hmi/static/app.js': restored['frontend/auth/web_hmi/static/app.js'],
        'frontend/auth/web_hmi/static/brakes.js': restored['frontend/auth/web_hmi/static/brakes.js'],
    }
    return records, originals


def _installer(targets) -> bytes:
    text = (HERE / 'installer.py').read_text(encoding='utf-8')
    if '__TARGETS__' not in text or '__DEPENDENCIES__' not in text:
        raise RuntimeError('Installer placeholders missing')
    text = text.replace('__TARGETS__', _py(targets)).replace('__DEPENDENCIES__', _py(DEPENDENCIES))
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    return _lf(text.encode('utf-8'), 'bundle.py')


def build(bundle: Path) -> dict:
    restore = _load_restore()
    records, originals = _records(restore)
    targets = {item['key']: item['before'] for item in records}
    if set(targets) & set(DEPENDENCIES):
        raise RuntimeError('Dependency overlaps a target')
    if bundle.exists():
        raise RuntimeError(f'Refuse to overwrite {bundle}')
    bundle.mkdir()
    for item in records:
        if item['before'] is not None:
            destination = bundle / 'original' / item['key']
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(originals[item['key']])
        destination = bundle / 'candidate' / item['key']
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(item['data'])
    recovery = bundle / 'recovery'
    recovery.mkdir()
    for name in ('start_hold_only.py', 'zzzz-day30-4e59f5a.conf'):
        data = _lf((ROOT / 'DAY 31' / 'hold-only-recovery' / name).read_bytes(), name)
        (recovery / name).write_bytes(data)
    for name in ('INSTALL.md', 'ROLLBACK.md', 'OFFLINE-LINUX-ACCEPTANCE-RUNBOOK.md'):
        data = (HERE / name).read_bytes().replace(b'\r\n', b'\n')
        _lf(data, name)
        (bundle / name).write_bytes(data)
    manifest = {
        'stage': 'D6.12',
        'requires_stage_b': {
            'commit': '98d8643150f17bb1a747a0b94ae258f7cfe5bab9',
            'archive': 'ugv-stage-b-final-source-9f84da1.zip',
            'archive_sha256': ARCHIVE_SHA,
            'archive_size': 147639,
        },
        'original': targets,
        'candidate': {item['key']: _sha(item['data']) for item in records},
        'dependencies': DEPENDENCIES,
    }
    (bundle / 'manifest.json').write_bytes(
        _lf((json.dumps(manifest, indent=2) + '\n').encode('utf-8'), 'manifest.json'))
    file_manifest = {
        'targets': [
            {
                'path': item['key'],
                'role': 'stage-b-replace' if item['before'] else 'runtime-add',
                'source': item['source'],
                'before': item['before'],
                'after': _sha(item['data']),
            }
            for item in sorted(records, key=lambda item: item['key'])
        ],
        'dependencies': [
            {'path': key, 'sha256': DEPENDENCIES[key], 'role': 'stage-b-unchanged'}
            for key in sorted(DEPENDENCIES)
        ],
        'not_in_package': [
            'pixhawk lua', 'nginx', 'tls', 'vesc', 'tests', 'screenshots', 'private baseline',
        ],
    }
    (bundle / 'FILE-MANIFEST.json').write_bytes(
        _lf((json.dumps(file_manifest, indent=2) + '\n').encode('utf-8'), 'FILE-MANIFEST.json'))
    (bundle / 'bundle.py').write_bytes(_installer(targets))
    files = sorted(path for path in bundle.rglob('*') if path.is_file())
    sums = ''.join(f'{_sha(path.read_bytes())}  {path.relative_to(bundle).as_posix()}\n' for path in files)
    (bundle / 'SHA256SUMS').write_bytes(_lf(sums.encode('utf-8'), 'SHA256SUMS'))
    return {
        'targets': len(records),
        'dependencies': len(DEPENDENCIES),
        'files': len(files) + 1,
    }


def zip_bundle(bundle: Path, destination: Path) -> tuple[int, str]:
    if destination.exists():
        raise RuntimeError(f'Refuse to overwrite {destination}')
    files = sorted(path for path in bundle.rglob('*') if path.is_file())
    with zipfile.ZipFile(destination, 'w') as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(bundle).as_posix())
            info.date_time = (2026, 12, 9, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    data = destination.read_bytes()
    return len(data), _sha(data)


if __name__ == '__main__':
    bundle = HERE / 'bundle'
    archive = HERE / 'ugv-stage-cd-d612.zip'
    summary = build(bundle)
    size, digest = zip_bundle(bundle, archive)
    record = f'size={size}\nsha256={digest}\ntargets={summary["targets"]}\ndependencies={summary["dependencies"]}\nbundle_files={summary["files"]}\n'
    (HERE / 'PACKAGE-SHA256.txt').write_bytes(record.encode('utf-8'))
    print(record, end='')
