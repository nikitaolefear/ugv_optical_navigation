"""Verify two clean Stage B bundles against the published inventory and sources."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

DAY = Path(__file__).resolve().parent
REPO = DAY.parent
sys.path.insert(0, str(REPO / 'DAY 31/integration'))
import bundle


def verify(package):
    pin = DAY / 'STAGE-B-SHA256SUMS'
    if (package / 'SHA256SUMS').read_bytes() != pin.read_bytes():
        raise ValueError('Generated SHA256SUMS differs from the DAY 33 pin')
    entries = [line.split('  ', 1)[1] for line in pin.read_text().splitlines()]
    paths = list(package.rglob('*'))
    actual = {path.relative_to(package).as_posix() for path in paths if path.is_file()}
    if (len(entries) != len(set(entries)) or set(entries) | {'SHA256SUMS'} != actual
            or any(path.is_symlink() for path in paths)):
        raise ValueError('Bundle inventory differs from the DAY 33 pin')
    subprocess.run(['sha256sum', '-c', '--strict', 'SHA256SUMS'], cwd=package, check=True)
    if (package / 'manifest.json').read_bytes() != (DAY / 'FILE-MANIFEST.json').read_bytes():
        raise ValueError('Install/rollback manifest differs from the DAY 33 pin')
    manifest = json.loads((package / 'manifest.json').read_text())
    if manifest['original'] != bundle.TARGETS or manifest['candidate'].keys() != bundle.TARGETS.keys():
        raise ValueError('Incorrect install/rollback target set')
    for kind, files in manifest.items():
        for name, expected in files.items():
            if bundle.digest(package / kind / name) != expected:
                raise ValueError(f'Incorrect {kind} digest for {name}')

    payload = bundle.PAYLOAD
    direct = {
        'acceptance/hmi_web_manual.py': payload.parent / 'hmi_web_manual.py',
        'candidate/frontend/auth/web_hmi/static/brakes.js': payload / 'frontend/brakes.js',
        'candidate/owner/owner/web_hmi/fc_boot_guard.py': bundle.FC_REBOOT / 'fc_boot_guard.py',
        'candidate/owner/disarm_control/ipc.py': bundle.STALE_SOCKET / 'ipc.py',
        'original/owner/disarm_control/ipc.py': bundle.STALE_SOCKET / 'ipc.baseline.py',
        'candidate/pixhawk/ugv_brake.lua': payload / 'pixhawk/ugv_brake.lua',
        'candidate/pixhawk/modules/web_manual_command.lua': payload / 'pixhawk/web_manual_command.lua',
        'candidate/pixhawk/modules/rc_arbiter.lua': bundle.DAY / 'rc_arbiter.lua',
    }
    for name in ('owner_bridge.py', 'control_authority.py', 'web_manual_link.py'):
        direct[f'candidate/owner/production_stop/{name}'] = payload / 'production_stop' / name
    for name, source in direct.items():
        if (package / name).read_bytes() != source.read_bytes():
            raise ValueError(f'Payload differs from source: {name}')
    print(f'{len(entries)} entries verified')


if __name__ == '__main__':
    with TemporaryDirectory() as directory:
        for name in ('first', 'second'):
            package = Path(directory) / name
            bundle.stage(package)
            verify(package)
    print('Both builds match the published inventory and all file digests')
