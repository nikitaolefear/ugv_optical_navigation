"""Build or apply the DAY 31 brake bundle. No service, FC or parameter writes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DAY = HERE.parent
PAYLOAD = DAY / 'patches/web-manual-service/payload'
STALE_SOCKET = DAY / 'patches/stale-socket'
FC_REBOOT = DAY.parent / 'DAY 32/patches/fc-reboot-safety'
ROOTS = {'owner': Path('/var/lib/ugv-day30-4e59f5a/payload'),
         'frontend': Path('/opt/ugv-disarm/package')}
TARGETS = {
    'owner/owner/web_hmi/pixhawk_telemetry.py': '59c34de14bf7fcc705ee1f2e5ad37734faefe56610bf8bfb503533e380d6b6a9',
    'owner/owner/web_hmi/fc_boot_guard.py': None,
    'owner/owner/stop_latch_test/hold_runner.py': '554a77f44eb28eea20862460b8e9354bdc33c55573f6de9117f59b35f3f1f3b3',
    'owner/production_stop/owner_bridge.py': 'f62201088ef44847fe7afc78e53ef563538bc7993b24711f191192247504aef8',
    'owner/production_stop/control_authority.py': None,
    'owner/production_stop/web_manual_link.py': None,
    'owner/disarm_control/ipc.py': 'f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9',
    'frontend/auth/web_hmi/telemetry_bridge.py': '28f60e8a1b1aef48a36451b048f0e5c0b73d5f00a391afd1b14e447862d8d785',
    'frontend/auth/web_hmi/static/brakes.js': '656aa2cbc5e84bb9cabb2a13031625c30757fa81b0455248be70cecacbb0da83',
    'frontend/auth/web_hmi/templates/index.html': 'd024e30a6d986e41dc0184e1be9f526a9e5f85383654e39905f3fb202c53c4d3',
}
DEPENDENCIES = {
    'frontend/auth/web_hmi/app.py': '7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b',
    'frontend/disarm_control/gateway.py': 'acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc',
    'frontend/disarm_control/ipc.py': '3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25',
    'owner/production_stop/brake_link.py': '19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae',
    'owner/production_stop/bench_brake_link.py': '1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af',
}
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
    site, relative = name.split('/', 1)
    return ROOTS[site] / relative


def stage(bundle):
    for name, expected in (TARGETS | DEPENDENCIES).items():
        if digest(live(name)) != expected:
            raise ValueError(f'Baseline mismatch: {name}')
    bundle.mkdir(mode=0o700)
    for name, expected in TARGETS.items():
        original, candidate = bundle / 'original' / name, bundle / 'candidate' / name
        candidate.parent.mkdir(parents=True, exist_ok=True)
        if expected is not None:
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(live(name), original)
            shutil.copy2(original, candidate)
            if digest(original) != expected:
                raise ValueError(f'Baseline changed during copy: {name}')
    candidate = bundle / 'candidate'
    subprocess.run(['git', 'apply', str(HERE / 'owner-launch.patch')],
                   cwd=candidate / 'owner', check=True)
    subprocess.run(['git', 'apply', str(FC_REBOOT / 'owner-telemetry.patch')],
                   cwd=candidate / 'owner', check=True)
    shutil.copyfile(FC_REBOOT / 'fc_boot_guard.py',
                    candidate / 'owner/owner/web_hmi/fc_boot_guard.py')
    subprocess.run(['git', 'apply', str(HERE / 'hmi-status.patch')],
                   cwd=candidate / 'frontend', check=True)
    for filename in ('owner_bridge.py', 'control_authority.py', 'web_manual_link.py'):
        shutil.copyfile(PAYLOAD / 'production_stop' / filename,
                        candidate / 'owner/production_stop' / filename)
    shutil.copyfile(STALE_SOCKET / 'ipc.py',
                    candidate / 'owner/disarm_control/ipc.py')
    shutil.copyfile(PAYLOAD / 'frontend/brakes.js',
                    candidate / 'frontend/auth/web_hmi/static/brakes.js')
    template = candidate / 'frontend/auth/web_hmi/templates/index.html'
    source = template.read_text()
    old = 'brakes.js?v=day30-hmi-go-banner'
    if source.count(old) != 1:
        raise ValueError('Unexpected brake script version')
    brakes_hash = digest(candidate / 'frontend/auth/web_hmi/static/brakes.js')
    template.write_text(source.replace(old, f'brakes.js?v=day31-{brakes_hash[:12]}'))
    fc = candidate / 'pixhawk'
    fc.mkdir()
    for src, name in ((PAYLOAD / 'pixhawk/ugv_brake.lua', 'ugv_brake.lua'),
                      (PAYLOAD / 'pixhawk/web_manual_command.lua', 'modules/web_manual_command.lua'),
                      (DAY / 'rc_arbiter.lua', 'modules/rc_arbiter.lua')):
        target = fc / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(src, target)
    reference = bundle / 'reference/pixhawk'
    reference.mkdir(parents=True)
    shutil.copyfile(DAY.parent / 'DAY 30/pixhawk/ugv_brake.lua', reference / 'ugv_brake.lua')
    shutil.copyfile(HERE / 'README.md', bundle / 'README.md')
    shutil.copyfile(Path(__file__), bundle / 'bundle.py')
    shutil.copytree(DAY / 'hold-only-recovery', bundle / 'recovery',
                    ignore=shutil.ignore_patterns('__pycache__'))
    acceptance = bundle / 'acceptance'
    acceptance.mkdir()
    for name in ('WEB-MANUAL-ACCEPTANCE.md', 'web_manual_record.py'):
        shutil.copyfile(DAY / name, acceptance / name)
    shutil.copyfile(PAYLOAD / 'frontend/tablet-a1035.html', acceptance / 'tablet-a1035.html')
    shutil.copyfile(PAYLOAD.parent / 'hmi_web_manual.py', acceptance / 'hmi_web_manual.py')
    candidates = {name: digest(candidate / name) for name in TARGETS}
    (bundle / 'manifest.json').write_text(
        json.dumps({'original': TARGETS, 'candidate': candidates}, indent=2) + '\n')
    files = sorted(path for path in bundle.rglob('*') if path.is_file())
    (bundle / 'SHA256SUMS').write_text(''.join(
        f'{digest(path)}  {path.relative_to(bundle)}\n' for path in files))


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


def replace(source, target):
    if not source.exists():
        target.unlink(missing_ok=True)
        return
    reference = target.with_name(
        'pixhawk_telemetry.py' if target.name == 'fc_boot_guard.py' else 'owner_bridge.py')
    owner = (target if target.exists() else reference).stat()
    fd, pathname = tempfile.mkstemp(prefix='.day31-', dir=target.parent)
    temporary = Path(pathname)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(source.read_bytes())
            os.fchown(stream.fileno(), owner.st_uid, owner.st_gid)
            os.fchmod(stream.fileno(), owner.st_mode & 0o777)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(target)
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
    manifest = json.loads((bundle / 'manifest.json').read_text())
    if manifest['original'] != TARGETS or set(manifest['candidate']) != set(TARGETS):
        raise ValueError('Invalid manifest targets')
    before, after = ('original', 'candidate') if action == 'install' else ('candidate', 'original')
    for kind in (before, after):
        for name, expected in manifest[kind].items():
            if digest(bundle / kind / name) != expected:
                raise ValueError(f'Bundle mismatch: {name}')
    dependencies = DEPENDENCIES if action == 'install' else {}
    for name, expected in (manifest[before] | dependencies).items():
        actual = digest(live(name))
        if actual != expected and (action != 'rollback' or actual != manifest[after][name]):
            raise ValueError(f'Unexpected installed file: {name}')
    changed = []
    try:
        for name in TARGETS:
            require_window()
            if digest(live(name)) != manifest[after][name]:
                replace(bundle / after / name, live(name))
                changed.append(name)
        require_recovery(bundle)
        if any(digest(live(name)) != expected for name, expected in manifest[after].items()):
            raise RuntimeError('Installed file hash mismatch')
    except BaseException:
        for name in reversed(changed):
            require_window()
            replace(bundle / before / name, live(name))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install', 'rollback'))
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.bundle.resolve())
    else:
        apply(args.bundle.resolve(), args.action)


if __name__ == '__main__':
    main()
