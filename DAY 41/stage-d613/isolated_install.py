"""Install, roll back, and recover D6.13 inside an isolated mount namespace."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUNDLE = HERE / 'bundle'
ROOTS = {
    'frontend': Path('/opt/ugv-disarm/package'),
    'owner': Path('/var/lib/ugv-day30-4e59f5a/payload'),
}
RECOVERY = {
    'start_hold_only.py': Path('/usr/local/libexec/ugv/start_hold_only.py'),
    'zzzz-day30-4e59f5a.conf': Path('/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf'),
}
PINS = {
    'frontend/auth/web_hmi/telemetry_bridge.py': Path('/mnt/c/Users/user/UGV-Day30/d63-isolated/stage-b-payload/candidate/frontend/auth/web_hmi/telemetry_bridge.py'),
    'owner/disarm_control/ipc.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 31/patches/stale-socket/ipc.py'),
    'owner/owner/web_hmi/fc_boot_guard.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 32/patches/fc-reboot-safety/fc_boot_guard.py'),
    'owner/owner/web_hmi/pixhawk_telemetry.py': Path('/mnt/c/Users/user/UGV-Day30/d63-isolated/stage-b-payload/candidate/owner/owner/web_hmi/pixhawk_telemetry.py'),
    'owner/production_stop/bench_brake_link.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 30/src/production_stop/bench_brake_link.py'),
    'owner/production_stop/brake_link.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 30/patches/control-source/payload/production_stop/brake_link.py'),
    'owner/production_stop/control_authority.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 31/patches/web-manual-service/payload/production_stop/control_authority.py'),
    'owner/production_stop/owner_bridge.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 31/patches/web-manual-service/payload/production_stop/owner_bridge.py'),
    'owner/production_stop/web_manual_link.py': Path('/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 31/patches/web-manual-service/payload/production_stop/web_manual_link.py'),
}


def digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def live(name: str) -> Path:
    site, relative = name.split('/', 1)
    return ROOTS[site] / relative


def seed():
    manifest = json.loads((BUNDLE / 'manifest.json').read_text(encoding='utf-8'))
    for name, before in manifest['original'].items():
        path = live(name)
        if before is None:
            if path.exists():
                raise RuntimeError(f'add target already present: {name}')
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BUNDLE / 'original' / name, path)
        if digest(path) != before:
            raise RuntimeError(f'seed mismatch: {name}')
    for name, expected in manifest['dependencies'].items():
        path = live(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PINS[name], path)
        if digest(path) != expected:
            raise RuntimeError(f'dependency mismatch: {name}')
    for name, destination in RECOVERY.items():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BUNDLE / 'recovery' / name, destination)
    inhibit = Path('/run/ugv-disarm-policy/inhibit')
    inhibit.parent.mkdir(parents=True, exist_ok=True)
    inhibit.write_text('inhibit\n', encoding='ascii')
    return manifest


def target_digests(manifest):
    return {name: digest(live(name)) for name in manifest['original']}


def run_bundle(action, probe=None):
    env = os.environ.copy()
    env.pop('UGV_INSTALLER_PROBE', None)
    if probe:
        env['UGV_INSTALLER_PROBE'] = probe
    return subprocess.run(
        ['python3', '-IB', 'bundle.py', action, '.'],
        cwd=BUNDLE, env=env, text=True, capture_output=True)


def find_unproven(probe):
    if probe == 'after_open_before_token':
        files = Path('/var/lib/ugv-day41-d613/active/files')
        found = [path for path in files.iterdir() if path.is_file()]
        if len(found) != 1:
            raise RuntimeError(f'expected one workspace file, found {found}')
        return found[0]
    # The first missing parent created by install is the unproven directory.
    manifest = json.loads((BUNDLE / 'manifest.json').read_text(encoding='utf-8'))
    for name, before in manifest['original'].items():
        if before is not None:
            continue
        parent = live(name).parent
        if parent.is_dir():
            return parent
    raise RuntimeError('unproven directory not found')


def journal(probe):
    manifest = seed()
    before = target_digests(manifest)
    killed = run_bundle('install', probe)
    if killed.returncode == 0:
        raise RuntimeError(f'{probe} install did not stop')
    unproven = find_unproven(probe)
    inode = unproven.stat().st_ino
    foreign = unproven.parent / 'foreign-d613.txt' if unproven.is_file() else unproven / 'foreign-d613.txt'
    if unproven.is_file():
        foreign = Path('/var/lib/ugv-day41-d613/active/foreign-d613.txt')
    foreign.write_text('foreign\n', encoding='ascii')
    foreign_inode = foreign.stat().st_ino
    rolled = run_bundle('rollback')
    if rolled.returncode == 0:
        raise RuntimeError(f'{probe} rollback exited zero')
    recovered = run_bundle('recover')
    if recovered.returncode != 0:
        raise RuntimeError(f'{probe} recover failed: {recovered.stderr}')
    if not unproven.exists() or unproven.stat().st_ino != inode:
        raise RuntimeError(f'{probe} unproven inode changed')
    if not foreign.exists() or foreign.stat().st_ino != foreign_inode:
        raise RuntimeError(f'{probe} foreign inode changed')
    if target_digests(manifest) != before:
        raise RuntimeError(f'{probe} target digests changed')
    print('JOURNAL', probe, 'recover', recovered.returncode, 'inode', inode)


def install_rollback():
    manifest = seed()
    before = target_digests(manifest)
    installed = run_bundle('install')
    if installed.returncode != 0:
        raise RuntimeError(installed.stderr or installed.stdout)
    for name, expected in manifest['candidate'].items():
        if digest(live(name)) != expected:
            raise RuntimeError(f'install hash mismatch: {name}')
    rolled = run_bundle('rollback')
    if rolled.returncode != 0:
        raise RuntimeError(rolled.stderr or rolled.stdout)
    if target_digests(manifest) != before:
        raise RuntimeError('rollback did not restore the seeded baseline')
    print('INSTALL_ROLLBACK', 'ok')


def main():
    if os.geteuid() != 0:
        raise SystemExit('isolated install requires the namespace root')
    subprocess.run(['sha256sum', '-c', '--strict', 'SHA256SUMS'], cwd=BUNDLE, check=True)
    journal('after_open_before_token')
    # A new namespace is not created here. The caller starts one process per case
    # only when argv asks for a single case. This process runs the three cases
    # only if the roots are reset by the wrapper between cases.
    print('CASE', sys.argv[1] if len(sys.argv) > 1 else 'missing')


if __name__ == '__main__':
    case = sys.argv[1]
    if os.geteuid() != 0:
        raise SystemExit('isolated install requires the namespace root')
    subprocess.run(['sha256sum', '-c', '--strict', 'SHA256SUMS'], cwd=BUNDLE, check=True)
    if case == 'install':
        install_rollback()
    elif case in ('after_open_before_token', 'mkdir_before_token'):
        journal(case)
    else:
        raise SystemExit('unknown case')
