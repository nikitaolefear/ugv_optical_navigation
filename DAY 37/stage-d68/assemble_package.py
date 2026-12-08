"""Seal the D6.8 Stage C/D bundle from the D6.3 candidate and its runtime imports.

The installer in the bundle only installs and rolls back. This script does not
run it and does not talk to the rover. It does not rewrite the sealed D6.4 archive.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
D63 = ROOT / 'DAY 37' / 'stage-d63'

PIN_APP = '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b'
PIN_INDEX = '84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da'
PIN_HOLD = 'ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488'
ARCHIVE_SHA = 'cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf'

DEPENDENCIES = {
    'frontend/auth/web_hmi/static/brakes.js':
        '454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99',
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


INSTALLER = r'''"""Install or roll back Stage C/D onto an exact Stage B tree.

Requires root, the inhibit marker, and inactive HMI units. A hash or baseline
mismatch raises before any live file is replaced. This module does not start
a service or a mission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

ROOTS = {'owner': Path('/var/lib/ugv-day30-4e59f5a/payload'),
         'frontend': Path('/opt/ugv-disarm/package')}
REFERENCE = {'frontend': 'auth/web_hmi/app.py',
             'owner': 'owner/stop_latch_test/hold_runner.py'}
TARGETS = __TARGETS__
DEPENDENCIES = __DEPENDENCIES__
RECOVERY_FILES = {
    'start_hold_only.py': Path('/usr/local/libexec/ugv/start_hold_only.py'),
    'zzzz-day30-4e59f5a.conf': Path('/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf'),
}
UNITS = ('ugv-hmi-auth.service', 'ugv-command-gateway.service', 'ugv-hmi.service')


def digest(path):
    if path.is_symlink():
        raise ValueError(f'Unexpected symlink: {path}')
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def live(name):
    if '\\' in name or name.startswith('/') or '..' in name.split('/'):
        raise ValueError(f'Invalid payload path: {name}')
    site, relative = name.split('/', 1)
    return ROOTS[site] / relative


def require_window():
    if os.geteuid() != 0:
        raise PermissionError('Install and rollback require root')
    if not Path('/run/ugv-disarm-policy/inhibit').is_file():
        raise RuntimeError('Active inhibit is required')
    for unit in UNITS:
        state = subprocess.check_output(
            ['systemctl', 'show', unit, '-p', 'ActiveState', '--value'], text=True)
        if state.strip() != 'inactive':
            raise RuntimeError(f'Unit must be inactive: {unit}')


def reference_stat(site):
    path = ROOTS[site] / REFERENCE[site]
    if not path.is_file() or path.is_symlink():
        raise RuntimeError(f'Ownership reference missing: {path}')
    return path.stat()


def ensure_parent(target, identity):
    missing = []
    parent = target.parent
    while not parent.exists():
        missing.append(parent)
        parent = parent.parent
    if parent.is_symlink():
        raise RuntimeError(f'Unexpected symlink: {parent}')
    created = []
    for directory in reversed(missing):
        directory.mkdir(mode=0o755)
        os.chown(directory, identity.st_uid, identity.st_gid)
        created.append(directory)
    return created


def prune_empty(start, stop):
    parent = start
    while parent != stop and parent.exists():
        if parent.is_symlink():
            raise RuntimeError(f'Unexpected symlink: {parent}')
        if any(parent.iterdir()):
            return
        parent.rmdir()
        parent = parent.parent


TEMP_PREFIX = '.day37-d68-'
LEGACY_PREFIX = '.day37-d64-'
JOURNAL_NAME = '.day37-d68-journal'
JOURNAL_HEADER = 'day37-d68-v1'
TEMP_NAME = re.compile(r'^\.day37-d68-[A-Za-z0-9_]{8}$')
INHIBIT = Path('/run/ugv-disarm-policy/inhibit')


def _relative_parent(relative):
    if '/' not in relative:
        return ''
    return relative.rsplit('/', 1)[0]


def _allowed_parents(site):
    parents = set()
    for name in TARGETS:
        name_site, relative = name.split('/', 1)
        if name_site == site:
            parents.add(_relative_parent(relative))
    return parents


def _reject(relative):
    raise RuntimeError(f'Unconfirmed temporary artifact: {relative}')


def _validate_relative(site, relative):
    if not isinstance(relative, str) or not relative or relative.startswith('/') or '\\' in relative or '\x00' in relative:
        _reject(relative)
    parts = relative.split('/')
    if any(part in ('', '.', '..') for part in parts):
        _reject(relative)
    if not TEMP_NAME.fullmatch(parts[-1]):
        _reject(relative)
    if _relative_parent(relative) not in _allowed_parents(site):
        _reject(relative)
    leaf = (ROOTS[site] / relative)
    if leaf == INHIBIT or INHIBIT in leaf.parents:
        _reject(relative)
    if any(leaf == live(name) for name in DEPENDENCIES):
        _reject(relative)
    return parts


def _journal_path(root):
    if root.is_symlink() or not root.is_dir():
        raise RuntimeError(f'Unexpected symlink: {root}')
    path = root / JOURNAL_NAME
    if path.is_symlink():
        _reject(JOURNAL_NAME)
    return path


def remember(temporary, stop):
    site = next(key for key, root in ROOTS.items() if root == stop)
    relative = temporary.relative_to(stop).as_posix()
    _validate_relative(site, relative)
    path = _journal_path(stop)
    if path.exists() or path.is_symlink():
        lines = _journal_lines(stop)
        if not lines or lines[0] != JOURNAL_HEADER:
            _reject(JOURNAL_NAME)
        payload = relative + '\n'
    else:
        payload = JOURNAL_HEADER + '\n' + relative + '\n'
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    try:
        os.write(descriptor, payload.encode('ascii'))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _journal_lines(root):
    path = root / JOURNAL_NAME
    if not path.exists() and not path.is_symlink():
        return []
    if path.is_symlink() or not stat.S_ISREG(os.lstat(path).st_mode):
        _reject(JOURNAL_NAME)
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        data = os.read(descriptor, 1024 * 1024)
        if os.read(descriptor, 1):
            _reject(JOURNAL_NAME)
    finally:
        os.close(descriptor)
    if b'\x00' in data or b'\r' in data:
        _reject(JOURNAL_NAME)
    try:
        text = data.decode('ascii')
    except UnicodeDecodeError:
        _reject(JOURNAL_NAME)
    if text and not text.endswith('\n'):
        _reject('partial journal')
    return text.splitlines()


def _unlink_recorded(site, relative):
    parts = _validate_relative(site, relative)
    current = ROOTS[site]
    for part in parts[:-1]:
        current = current / part
        if current.is_symlink():
            _reject(relative)
        if not current.exists():
            return
        if not current.is_dir():
            _reject(relative)
    leaf = current / parts[-1]
    if leaf.is_symlink():
        _reject(relative)
    if not leaf.exists():
        return
    info = os.lstat(leaf)
    if not stat.S_ISREG(info.st_mode):
        _reject(relative)
    os.unlink(leaf)
    prune_empty(leaf.parent, ROOTS[site])


def _remove_journal(root):
    path = root / JOURNAL_NAME
    if not path.exists() and not path.is_symlink():
        return
    lines = _journal_lines(root)
    if not lines or lines[0] != JOURNAL_HEADER:
        _reject(JOURNAL_NAME)
    if path.is_symlink() or not stat.S_ISREG(os.lstat(path).st_mode):
        _reject(JOURNAL_NAME)
    os.unlink(path)


def reclaim():
    for site, root in ROOTS.items():
        if root.is_symlink():
            raise RuntimeError(f'Unexpected symlink: {root}')
        lines = _journal_lines(root)
        if not lines:
            if (root / JOURNAL_NAME).exists() or (root / JOURNAL_NAME).is_symlink():
                _reject(JOURNAL_NAME)
            continue
        if lines[0] != JOURNAL_HEADER:
            _reject(JOURNAL_NAME)
        for relative in lines[1:]:
            _unlink_recorded(site, relative)
    for name in TARGETS:
        site = name.split('/', 1)[0]
        parent = live(name).parent
        if parent.is_symlink():
            raise RuntimeError(f'Unexpected symlink: {parent}')
        if not parent.exists():
            continue
        if not parent.is_dir():
            _reject(parent.name)
        for child in parent.iterdir():
            if child.parent == ROOTS[site] and child.name == JOURNAL_NAME:
                continue
            if child.name.startswith(TEMP_PREFIX) or child.name.startswith(LEGACY_PREFIX):
                _reject(child.name)
    for root in ROOTS.values():
        _remove_journal(root)


def replace(source, target, identity, stop):
    if not source.exists():
        if target.is_symlink():
            raise RuntimeError(f'Unexpected symlink: {target}')
        target.unlink(missing_ok=True)
        prune_empty(target.parent, stop)
        return
    if target.parent.is_symlink():
        raise RuntimeError(f'Unexpected symlink: {target.parent}')
    ensure_parent(target, identity)
    fd, pathname = tempfile.mkstemp(prefix=TEMP_PREFIX, dir=target.parent)
    temporary = Path(pathname)
    try:
        try:
            remember(temporary, stop)
        except BaseException:
            os.close(fd)
            raise
        with os.fdopen(fd, 'wb') as stream:
            stream.write(source.read_bytes())
            os.fchown(stream.fileno(), identity.st_uid, identity.st_gid)
            os.fchmod(stream.fileno(), identity.st_mode & 0o777)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(target)
        directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def require_recovery(bundle):
    for name, installed in RECOVERY_FILES.items():
        expected = digest(bundle / 'recovery' / name)
        if expected is None or digest(installed) != expected:
            raise RuntimeError(f'Current HOLD-only recovery required: {installed}')


def apply(bundle, action):
    require_window()
    subprocess.run(['sha256sum', '-c', '--strict', 'SHA256SUMS'], cwd=bundle, check=True)
    require_recovery(bundle)
    manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['original'] != TARGETS or set(manifest['candidate']) != set(TARGETS):
        raise ValueError('Invalid manifest targets')
    if set(DEPENDENCIES) & set(TARGETS):
        raise ValueError('Dependency overlaps a target')
    before, after = ('original', 'candidate') if action == 'install' else ('candidate', 'original')
    for kind in (before, after):
        for name, expected in manifest[kind].items():
            if digest(bundle / kind / name) != expected:
                raise ValueError(f'Bundle mismatch: {name}')
    for name, expected in (manifest[before] | DEPENDENCIES).items():
        actual = digest(live(name))
        if actual != expected and (action != 'rollback' or actual != manifest[after].get(name)):
            raise ValueError(f'Unexpected installed file: {name}')
    identities = {site: reference_stat(site) for site in ROOTS}
    changed = []
    try:
        try:
            for name in TARGETS:
                require_window()
                if digest(live(name)) != manifest[after][name]:
                    site = name.split('/', 1)[0]
                    replace(bundle / after / name, live(name), identities[site], ROOTS[site])
                    changed.append(name)
            require_recovery(bundle)
            if any(digest(live(name)) != expected for name, expected in manifest[after].items()):
                raise RuntimeError('Installed file hash mismatch')
        except BaseException:
            for name in reversed(changed):
                require_window()
                site = name.split('/', 1)[0]
                replace(bundle / before / name, live(name), identities[site], ROOTS[site])
            raise
    finally:
        reclaim()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'rollback'))
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    apply(args.bundle.resolve(), args.action)


if __name__ == '__main__':
    main()
'''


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
    }
    return records, originals


def _installer(targets) -> bytes:
    text = INSTALLER.replace('__TARGETS__', _py(targets)).replace('__DEPENDENCIES__', _py(DEPENDENCIES))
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
    for name in ('INSTALL.md', 'ROLLBACK.md'):
        data = (HERE / name).read_bytes().replace(b'\r\n', b'\n')
        _lf(data, name)
        (bundle / name).write_bytes(data)
    manifest = {
        'stage': 'D6.8',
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
            info.date_time = (2026, 12, 8, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    data = destination.read_bytes()
    return len(data), _sha(data)


if __name__ == '__main__':
    bundle = HERE / 'bundle'
    archive = HERE / 'ugv-stage-cd-d68.zip'
    summary = build(bundle)
    size, digest = zip_bundle(bundle, archive)
    record = f'size={size}\nsha256={digest}\ntargets={summary["targets"]}\ndependencies={summary["dependencies"]}\nbundle_files={summary["files"]}\n'
    (HERE / 'PACKAGE-SHA256.txt').write_bytes(record.encode('utf-8'))
    print(record, end='')
