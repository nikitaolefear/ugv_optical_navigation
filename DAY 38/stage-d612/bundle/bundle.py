"""Install or roll back Stage C/D onto an exact Stage B tree.

Requires root, the inhibit marker, and inactive HMI units. A hash or baseline
mismatch raises before any live file is replaced. This module does not start
a service or a mission, and it does not restart an installation after a crash.

Threat model: crash, SIGKILL, EIO, a forged path in a journal, symlink and
path escapes, and a second installer process. A compromised root can already
rewrite these files; this installer does not claim to stop that root.
"""
import argparse
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import subprocess

ROOTS = {'owner': Path('/var/lib/ugv-day30-4e59f5a/payload'),
         'frontend': Path('/opt/ugv-disarm/package')}
REFERENCE = {'frontend': 'auth/web_hmi/app.py',
             'owner': 'owner/stop_latch_test/hold_runner.py'}
TARGETS = {
    'frontend/DAY 34/patches/linear-motion/linear_controller.py': None,
    'frontend/DAY 34/prep/along_track.py': None,
    'frontend/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py': None,
    'frontend/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 32/patches/fc-reboot-safety/fc_boot_guard.py': None,
    'frontend/DAY 36/stage-c1/mission_backend.py': None,
    'frontend/DAY 36/stage-c2/odometry_twist.py': None,
    'frontend/DAY 36/stage-d1/velocity_stationary.py': None,
    'frontend/DAY 36/stage-d3/owner_mission.py': None,
    'frontend/DAY 36/stage-d4/hmi_mission.py': None,
    'frontend/auth/web_hmi/app.py': '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b',
    'frontend/auth/web_hmi/static/app.js': '640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf',
    'frontend/auth/web_hmi/static/brakes.js': '454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99',
    'frontend/auth/web_hmi/static/disarm.js': None,
    'frontend/auth/web_hmi/static/mission_hmi.js': None,
    'frontend/auth/web_hmi/templates/index.html': '84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da',
    'frontend/auth/web_hmi/templates/mission_section.html': None,
    'frontend/disarm_control/engine.py': None,
    'frontend/disarm_control/ledger_policy.py': None,
    'frontend/pose_transform_2d.py': None,
    'owner/DAY 34/patches/linear-motion/linear_controller.py': None,
    'owner/DAY 34/prep/along_track.py': None,
    'owner/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py': None,
    'owner/DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1/DAY 32/patches/fc-reboot-safety/fc_boot_guard.py': None,
    'owner/DAY 36/stage-c1/mission_backend.py': None,
    'owner/DAY 36/stage-c2/odometry_twist.py': None,
    'owner/DAY 36/stage-d1/velocity_stationary.py': None,
    'owner/DAY 36/stage-d3/owner_mission.py': None,
    'owner/DAY 36/stage-d6/owner_runtime.py': None,
    'owner/DAY 37/stage-d63/mission_owner_hook.py': None,
    'owner/disarm_control/engine.py': None,
    'owner/disarm_control/ledger_policy.py': None,
    'owner/owner/stop_latch_test/hold_runner.py': 'ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488',
    'owner/pose_transform_2d.py': None,
}
DEPENDENCIES = {
    'frontend/auth/web_hmi/telemetry_bridge.py': 'c0d42266fb63ba1684b0bf780b70da4803a4c546be5e150882e43934ccffce12',
    'frontend/disarm_control/gateway.py': 'acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc',
    'frontend/disarm_control/ipc.py': '3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25',
    'owner/disarm_control/ipc.py': 'c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf',
    'owner/owner/web_hmi/fc_boot_guard.py': 'f6630fcbd5d150acd7b1a38a29ad5634b0fb7d1d2d757933b52861f1b691acf2',
    'owner/owner/web_hmi/pixhawk_telemetry.py': '4466012cde00d879b486e522b21045380541d75b4151067796b431fb8eec5b71',
    'owner/production_stop/bench_brake_link.py': '1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af',
    'owner/production_stop/brake_link.py': '19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae',
    'owner/production_stop/control_authority.py': '22ab653978888c99bc0286fabec801f4ff3a581bebcb92a775b8e794d03139bb',
    'owner/production_stop/owner_bridge.py': 'b9135d9d6448feb079bd8179de6c3a6aa48a6953c4875cfb766de4860c6accdd',
    'owner/production_stop/web_manual_link.py': '329f8e4d842b1906e22f4cd3a66bdc6ee89ef726a026eec81300b6029955b9b1',
}
RECOVERY_FILES = {
    'start_hold_only.py': Path('/usr/local/libexec/ugv/start_hold_only.py'),
    'zzzz-day30-4e59f5a.conf': Path('/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf'),
}
UNITS = ('ugv-hmi-auth.service', 'ugv-command-gateway.service', 'ugv-hmi.service')
WORKSPACE = Path('/var/lib/ugv-day38-d612')
ACTIVE = WORKSPACE / 'active'
FILES = ACTIVE / 'files'
INTENT = ACTIVE / 'intent'
LOCK_PATH = WORKSPACE / 'installer.lock'
TOKEN_ATTR = b'user.ugv_d612'
INHIBIT = Path('/run/ugv-disarm-policy/inhibit')
_LOCK = None


def probe(name):
    if os.environ.get('UGV_INSTALLER_PROBE') == name:
        os.kill(os.getpid(), signal.SIGKILL)


def digest(path):
    if path.is_symlink():
        raise ValueError(f'Unexpected symlink: {path}')
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def live(name):
    if '\\' in name or name.startswith('/') or '..' in name.split('/'):
        raise ValueError(f'Invalid payload path: {name}')
    site, relative = name.split('/', 1)
    current = ROOTS[site]
    if current.is_symlink():
        raise ValueError(f'Unexpected symlink: {current}')
    for part in relative.split('/'):
        if part in ('', '.', '..'):
            raise ValueError(f'Invalid payload path: {name}')
        current = current / part
        if current.is_symlink():
            raise ValueError(f'Unexpected symlink: {current}')
    return current


def require_window():
    if os.geteuid() != 0:
        raise PermissionError('Install and rollback require root')
    if not INHIBIT.is_file() or INHIBIT.is_symlink():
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


def _fsync_dir(path):
    if path.is_symlink():
        raise RuntimeError(f'Unexpected symlink: {path}')
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _reject(detail):
    raise RuntimeError(f'Unconfirmed transaction state: {detail}')


def _walk(root, relative):
    if not relative or relative.startswith('/') or '\\' in relative or '\x00' in relative:
        _reject(relative)
    parts = relative.split('/')
    if any(part in ('', '.', '..') for part in parts):
        _reject(relative)
    if root.is_symlink() or not root.is_dir():
        _reject(root.name)
    current = root
    for part in parts:
        current = current / part
        if current.is_symlink():
            _reject(relative)
    return current


class Intent:
    def __init__(self):
        self.token = None
        self.lines = []

    def load(self):
        if INTENT.is_symlink():
            _reject('intent symlink')
        if not INTENT.exists():
            return False
        info = os.lstat(INTENT)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or (info.st_mode & 0o077):
            _reject('intent permissions')
        descriptor = os.open(INTENT, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            data = os.read(descriptor, 1024 * 1024)
            if os.read(descriptor, 1):
                _reject('intent too large')
        finally:
            os.close(descriptor)
        if b'\x00' in data or b'\r' in data:
            _reject('intent encoding')
        try:
            text = data.decode('ascii')
        except UnicodeDecodeError:
            _reject('intent encoding')
        if text and not text.endswith('\n'):
            text = text.rsplit('\n', 1)[0]
            if text:
                text += '\n'
            else:
                _reject('partial intent')
        lines = text.splitlines()
        if not lines or not lines[0].startswith('d612-v1 '):
            _reject('intent header')
        token = lines[0].split(' ', 1)[1]
        if len(token) != 32 or any(char not in '0123456789abcdef' for char in token):
            _reject('intent token')
        self.token = token.encode('ascii')
        self.lines = lines[1:]
        return True


def _append(line):
    descriptor = os.open(INTENT, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
    try:
        os.write(descriptor, (line + '\n').encode('ascii'))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _prepare_workspace():
    global _LOCK
    probe('before_workspace')
    if WORKSPACE.is_symlink():
        _reject('workspace symlink')
    if WORKSPACE.exists():
        info = os.lstat(WORKSPACE)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or (info.st_mode & 0o077):
            _reject('workspace permissions')
    else:
        WORKSPACE.mkdir(mode=0o700)
        os.chmod(WORKSPACE, 0o700)
    _fsync_dir(WORKSPACE.parent)
    probe('after_workspace')
    descriptor = os.open(LOCK_PATH, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        os.close(descriptor)
        if error.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
            raise RuntimeError('Another installer holds the transaction lock') from error
        raise
    _LOCK = descriptor
    if ACTIVE.is_symlink() or FILES.is_symlink():
        _reject('transaction symlink')
    ACTIVE.mkdir(mode=0o700, exist_ok=True)
    FILES.mkdir(mode=0o700, exist_ok=True)
    os.chmod(ACTIVE, 0o700)
    os.chmod(FILES, 0o700)
    for root in ROOTS.values():
        if not root.exists() or root.is_symlink():
            _reject(root.name)
        if os.stat(WORKSPACE).st_dev != os.stat(root).st_dev:
            raise RuntimeError('Transaction workspace is not on the target filesystem')


def _new_intent():
    token = os.urandom(16).hex()
    descriptor = os.open(INTENT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
        os.write(descriptor, f'd612-v1 {token}\n'.encode('ascii'))
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    _fsync_dir(ACTIVE)
    probe('after_intent')
    return token.encode('ascii')


def _token_of(path):
    try:
        return os.getxattr(path, TOKEN_ATTR, follow_symlinks=False)
    except OSError:
        return None


def _intent_maps(intent):
    ready = {}
    created = {}
    for line in intent.lines:
        parts = line.split('\t')
        if not parts or not parts[0]:
            _reject('blank intent')
        if parts[0] == 'ready' and len(parts) == 8:
            ready[parts[1]] = parts
        elif parts[0] == 'created' and len(parts) == 4:
            created[parts[1]] = parts
        elif parts[0] == 'reserve' and len(parts) == 2:
            continue
        elif parts[0] == 'published' and len(parts) == 6:
            continue
        elif parts[0] == 'absent' and len(parts) == 3:
            continue
        elif parts[0] == 'owned' and len(parts) == 5:
            continue
        elif parts[0] == 'preserved' and ((parts[1] == 'file' and len(parts) == 5) or
                                          (parts[1] == 'dir' and len(parts) == 6)):
            continue
        else:
            _reject(line)
    return ready, created


def _clean_workspace_files(intent):
    ready, created = _intent_maps(intent)
    identities = {**created, **ready}
    for name, parts in identities.items():
        if '/' in name or name.startswith('.') or name in ('', '.', '..'):
            _reject(name)
        path = FILES / name
        if path.is_symlink() or not path.exists():
            continue
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode):
            continue
        device = parts[2] if parts[0] == 'created' else parts[4]
        inode = parts[3] if parts[0] == 'created' else parts[5]
        if str(info.st_dev) != device or str(info.st_ino) != inode:
            continue
        if _token_of(path) != intent.token or path == INHIBIT:
            continue
        os.unlink(path)


def _remove_owned_directories(intent):
    owned = []
    absent = set()
    for line in intent.lines:
        parts = line.split('\t')
        if parts[0] == 'absent' and len(parts) == 3:
            absent.add((parts[1], parts[2]))
        elif parts[0] == 'owned' and len(parts) == 5:
            owned.append(parts)
    for site, relative, device, inode in ((item[1], item[2], item[3], item[4]) for item in reversed(owned)):
        if site not in ROOTS or (site, relative) not in absent:
            _reject(relative)
        path = _walk(ROOTS[site], relative)
        if path == INHIBIT or INHIBIT in path.parents:
            _reject('inhibit')
        if not path.exists():
            continue
        info = os.lstat(path)
        proven = (stat.S_ISDIR(info.st_mode) and str(info.st_dev) == device and
                  str(info.st_ino) == inode and _token_of(path) == intent.token)
        if not proven or any(path.iterdir()):
            continue
        path.rmdir()
        _fsync_dir(path.parent)


def _preserved_maps(intent):
    files, directories = {}, {}
    for line in intent.lines:
        parts = line.split('\t')
        if not parts or parts[0] != 'preserved':
            continue
        if parts[1] == 'file' and len(parts) == 5:
            if parts[2] in files or '/' in parts[2] or parts[2] in ('', '.', '..'):
                _reject(parts[2])
            files[parts[2]] = (parts[3], parts[4])
        elif parts[1] == 'dir' and len(parts) == 6:
            if parts[2] not in ROOTS or (parts[2], parts[3]) in directories:
                _reject(parts[3])
            directories[(parts[2], parts[3])] = (parts[4], parts[5])
        else:
            _reject(line)
    return files, directories


def _preserved_file(intent, path):
    files, _directories = _preserved_maps(intent)
    record = files.get(path.name)
    if record is None or path.is_symlink() or not path.is_file():
        return False
    info = os.lstat(path)
    return (stat.S_ISREG(info.st_mode) and str(info.st_dev) == record[0] and
            str(info.st_ino) == record[1] and _token_of(path) != intent.token)


def _preserved_dir(intent, site, relative, path):
    _files, directories = _preserved_maps(intent)
    record = directories.get((site, relative))
    if record is None or path.is_symlink() or not path.is_dir():
        return False
    info = os.lstat(path)
    return (stat.S_ISDIR(info.st_mode) and str(info.st_dev) == record[0] and
            str(info.st_ino) == record[1] and _token_of(path) != intent.token)


def _unproven(intent):
    ready, created = _intent_maps(intent)
    identities = {**created, **ready}
    problems = []
    if FILES.exists():
        for child in FILES.iterdir():
            if _preserved_file(intent, child):
                continue
            problems.append(child.name)
            if child.name in identities and child.is_symlink():
                continue
    owned = {}
    absent = set()
    for line in intent.lines:
        parts = line.split('\t')
        if parts[0] == 'absent' and len(parts) == 3:
            absent.add((parts[1], parts[2]))
        elif parts[0] == 'owned' and len(parts) == 5:
            owned[(parts[1], parts[2])] = parts
    for site, relative in sorted(absent):
        if site not in ROOTS:
            problems.append(relative)
            continue
        path = _walk(ROOTS[site], relative)
        if not path.exists():
            continue
        record = owned.get((site, relative))
        info = os.lstat(path)
        proven = (record is not None and stat.S_ISDIR(info.st_mode) and
                  str(info.st_dev) == record[3] and str(info.st_ino) == record[4] and
                  _token_of(path) == intent.token)
        if not proven and not _preserved_dir(intent, site, relative, path):
            problems.append(relative)
    return problems


def _preserved_remaining(intent):
    files, directories = _preserved_maps(intent)
    for name, (device, inode) in files.items():
        path = FILES / name
        if path.is_symlink() or not path.is_file():
            continue
        info = os.lstat(path)
        if (str(info.st_dev) == device and str(info.st_ino) == inode and
                _token_of(path) != intent.token):
            return True
    for (site, relative), (device, inode) in directories.items():
        path = _walk(ROOTS[site], relative)
        if path.is_symlink() or not path.exists():
            continue
        info = os.lstat(path)
        if (stat.S_ISDIR(info.st_mode) and str(info.st_dev) == device and
                str(info.st_ino) == inode and _token_of(path) != intent.token):
            return True
    return False


def reclaim():
    probe('during_reclaim')
    intent = Intent()
    if not intent.load():
        return
    _clean_workspace_files(intent)
    probe('reclaim_directories')
    _remove_owned_directories(intent)
    problems = _unproven(intent)
    if problems:
        _reject(problems[0])
    remaining = False
    for line in intent.lines:
        parts = line.split('\t')
        if parts[0] != 'owned' or len(parts) != 5 or parts[1] not in ROOTS:
            continue
        path = _walk(ROOTS[parts[1]], parts[2])
        if path.exists():
            remaining = True
    if not remaining and not _preserved_remaining(intent) and INTENT.exists() and not INTENT.is_symlink():
        os.unlink(INTENT)
    if FILES.exists() and not FILES.is_symlink() and not any(FILES.iterdir()):
        FILES.rmdir()
    if ACTIVE.exists() and not ACTIVE.is_symlink() and not any(ACTIVE.iterdir()):
        ACTIVE.rmdir()
    if WORKSPACE.exists() and not any(WORKSPACE.iterdir()):
        WORKSPACE.rmdir()


def _create_directories(target, site, token, identity):
    relative_parent = target.parent.relative_to(ROOTS[site]).as_posix()
    if relative_parent == '.':
        return
    current = ROOTS[site]
    built = []
    for part in relative_parent.split('/'):
        current = current / part
        built.append(current)
        if current.is_symlink():
            raise RuntimeError(f'Unexpected symlink: {current}')
        if current.exists():
            if not current.is_dir():
                raise RuntimeError(f'Unexpected file: {current}')
            continue
        relative = current.relative_to(ROOTS[site]).as_posix()
        _append(f'absent\t{site}\t{relative}')
        current.mkdir(mode=0o755)
        os.chmod(current, 0o755)
        os.chown(current, identity.st_uid, identity.st_gid)
        probe('mkdir_before_token')
        os.setxattr(current, TOKEN_ATTR, token, follow_symlinks=False)
        info = os.lstat(current)
        _append(f'owned\t{site}\t{relative}\t{info.st_dev}\t{info.st_ino}')
        probe('during_mkdir')
        _fsync_dir(current.parent)


def replace(source, target, identity, site, token):
    if target.is_symlink() or target.parent.is_symlink():
        raise RuntimeError(f'Unexpected symlink: {target}')
    if not source.exists():
        if target.exists():
            os.unlink(target)
        return
    _create_directories(target, site, token, identity)
    name = f'f{os.urandom(8).hex()}'
    path = FILES / name
    _append(f'reserve\t{name}')
    probe('before_temp')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
        info = os.fstat(descriptor)
        probe('after_open_before_token')
        os.setxattr(path, TOKEN_ATTR, token, follow_symlinks=False)
        _append(f'created\t{name}\t{info.st_dev}\t{info.st_ino}')
        probe('after_temp')
        data = source.read_bytes()
        os.write(descriptor, data[:1] if data else b'')
        probe('during_write')
        os.write(descriptor, data[1:] if data else b'')
        os.fchown(descriptor, identity.st_uid, identity.st_gid)
        os.fchmod(descriptor, identity.st_mode & 0o777)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    _fsync_dir(FILES)
    relative = target.relative_to(ROOTS[site]).as_posix()
    file_info = os.lstat(path)
    file_hash = hashlib.sha256(data).hexdigest()
    _append(
        f'ready\t{name}\t{site}\t{relative}\t{file_info.st_dev}\t{file_info.st_ino}\t'
        f'{file_info.st_size}\t{file_hash}')
    probe('before_rename')
    os.replace(path, target)
    probe('after_rename')
    _fsync_dir(target.parent)
    published = os.lstat(target)
    if (published.st_dev, published.st_ino) != (file_info.st_dev, file_info.st_ino):
        _reject(relative)
    if _token_of(target) != token:
        _reject(relative)
    _append(
        f'published\t{site}\t{relative}\t{published.st_dev}\t{published.st_ino}\t{file_hash}')


def require_recovery(bundle):
    for name, installed in RECOVERY_FILES.items():
        expected = digest(bundle / 'recovery' / name)
        if expected is None or digest(installed) != expected:
            raise RuntimeError(f'Current HOLD-only recovery required: {installed}')


def _release_lock():
    global _LOCK
    if _LOCK is not None:
        fcntl.flock(_LOCK, fcntl.LOCK_UN)
        os.close(_LOCK)
        _LOCK = None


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
    _prepare_workspace()
    try:
        intent = Intent()
        if not intent.load():
            token = _new_intent()
        else:
            token = intent.token
        changed = []
        try:
            try:
                restored = 0
                for name in TARGETS:
                    require_window()
                    if digest(live(name)) != manifest[after][name]:
                        if action == 'rollback' and restored == 0:
                            probe('during_rollback')
                        site = name.split('/', 1)[0]
                        replace(bundle / after / name, live(name), identities[site], site, token)
                        restored += 1
                        changed.append(name)
                        if action == 'rollback' and restored == 1:
                            probe('rollback_mid')
                require_recovery(bundle)
                if any(digest(live(name)) != expected for name, expected in manifest[after].items()):
                    raise RuntimeError('Installed file hash mismatch')
            except BaseException:
                probe('during_rollback')
                for index, name in enumerate(reversed(changed)):
                    if index == 1:
                        probe('rollback_mid')
                    require_window()
                    site = name.split('/', 1)[0]
                    replace(bundle / before / name, live(name), identities[site], site, token)
                raise
        finally:
            reclaim()
    finally:
        _release_lock()


def _record_preserved(intent):
    """Record unproven objects by inode. Do not delete them and do not use the name alone."""
    ready, created = _intent_maps(intent)
    identities = {**created, **ready}
    files, directories = _preserved_maps(intent)
    if FILES.exists():
        for child in sorted(FILES.iterdir(), key=lambda item: item.name):
            if child.is_symlink() or not stat.S_ISREG(os.lstat(child).st_mode):
                _reject('unclassified workspace object ' + child.name)
            info = os.lstat(child)
            if (child.name in identities and _token_of(child) == intent.token and
                    str(info.st_dev) == (identities[child.name][2] if identities[child.name][0] == 'created'
                                         else identities[child.name][4]) and
                    str(info.st_ino) == (identities[child.name][3] if identities[child.name][0] == 'created'
                                         else identities[child.name][5])):
                continue
            if _token_of(child) == intent.token:
                _reject('token without journal identity ' + child.name)
            current = files.get(child.name)
            observed = (str(info.st_dev), str(info.st_ino))
            if current == observed:
                continue
            if current is not None:
                _reject('preserved inode changed ' + child.name)
            _append(f'preserved\tfile\t{child.name}\t{info.st_dev}\t{info.st_ino}')
            files[child.name] = observed
    for line in list(intent.lines):
        parts = line.split('\t')
        if parts[0] != 'absent' or len(parts) != 3 or parts[1] not in ROOTS:
            continue
        site, relative = parts[1], parts[2]
        path = _walk(ROOTS[site], relative)
        if not path.exists():
            continue
        info = os.lstat(path)
        owned = None
        for owned_line in intent.lines:
            owned_parts = owned_line.split('\t')
            if (owned_parts[0] == 'owned' and len(owned_parts) == 5 and
                    owned_parts[1] == site and owned_parts[2] == relative):
                owned = owned_parts
        if (owned is not None and stat.S_ISDIR(info.st_mode) and
                str(info.st_dev) == owned[3] and str(info.st_ino) == owned[4] and
                _token_of(path) == intent.token):
            continue
        if _token_of(path) == intent.token:
            _reject('token without directory identity ' + relative)
        current = directories.get((site, relative))
        observed = (str(info.st_dev), str(info.st_ino))
        if current == observed:
            continue
        if current is not None:
            _reject('preserved inode changed ' + relative)
        _append(f'preserved\tdir\t{site}\t{relative}\t{info.st_dev}\t{info.st_ino}')
        directories[(site, relative)] = observed


def recover(bundle):
    """Finish a fail-closed transaction without deleting an unproven object.

    Production files are not replaced. A preserved record stores the device
    and inode observed now. A later reclaim may delete only a token-and-inode
    match. Everything else stays, including a foreign file.
    """
    require_window()
    subprocess.run(['sha256sum', '-c', '--strict', 'SHA256SUMS'], cwd=bundle, check=True)
    require_recovery(bundle)
    manifest = json.loads((bundle / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['original'] != TARGETS or set(manifest['candidate']) != set(TARGETS):
        raise ValueError('Invalid manifest targets')
    for name, expected in manifest['original'].items():
        actual = digest(live(name))
        if actual != expected and actual != manifest['candidate'].get(name):
            _reject('production drift ' + name)
    before = {name: digest(live(name)) for name in manifest['original']}
    _prepare_workspace()
    try:
        intent = Intent()
        if not intent.load():
            return
        _record_preserved(intent)
        intent = Intent()
        if not intent.load():
            _reject('intent disappeared')
        held = []
        files, directories = _preserved_maps(intent)
        for name, (device, inode) in files.items():
            path = FILES / name
            info = os.lstat(path)
            held.append((path, info.st_dev, info.st_ino, device, inode))
        for (site, relative), (device, inode) in directories.items():
            path = _walk(ROOTS[site], relative)
            info = os.lstat(path)
            held.append((path, info.st_dev, info.st_ino, device, inode))
        reclaim()
        for path, device, inode, recorded_device, recorded_inode in held:
            if path.is_symlink() or not path.exists():
                _reject('preserved object lost ' + path.name)
            info = os.lstat(path)
            if (str(info.st_dev) != recorded_device or str(info.st_ino) != recorded_inode or
                    (info.st_dev, info.st_ino) != (device, inode)):
                _reject('preserved identity changed ' + path.name)
            if _token_of(path) == intent.token:
                _reject('preserved object gained the transaction token ' + path.name)
        for name, expected in before.items():
            if digest(live(name)) != expected:
                _reject('production changed during recovery ' + name)
        if not INHIBIT.is_file() or INHIBIT.is_symlink():
            _reject('inhibit')
    finally:
        _release_lock()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('install', 'rollback', 'recover'))
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    bundle = args.bundle.resolve()
    if args.action == 'recover':
        recover(bundle)
    else:
        apply(bundle, args.action)


if __name__ == '__main__':
    main()
