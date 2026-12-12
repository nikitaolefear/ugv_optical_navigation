"""Seal the D6.13 Stage C/D bundle from the D6.12 bundle and the targeted fixes."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCE = ROOT / 'DAY 38' / 'stage-d612' / 'bundle'
BUNDLE = HERE / 'bundle'
ARCHIVE = HERE / 'ugv-stage-cd-d613.zip'

IPC_BEFORE = '3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25'
GATEWAY_BEFORE = 'acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc'
ARCHIVE_SHA = 'cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lf(data: bytes, label: str) -> bytes:
    if b'\r' in data:
        raise RuntimeError(f'CR is not allowed in {label}')
    return data


def py_dict(mapping) -> str:
    lines = ['{']
    for key in sorted(mapping):
        value = mapping[key]
        literal = 'None' if value is None else repr(value)
        lines.append(f'    {key!r}: {literal},')
    lines.append('}')
    return '\n'.join(lines)


def replace_block(text: str, name: str, mapping) -> str:
    start = text.index(name + ' = {')
    end = text.index('\n}', start) + 2
    return text[:start] + name + ' = ' + py_dict(mapping) + text[end:]


def main():
    stage_b = ROOT / 'DAY 35' / 'stage-b-final-package' / 'ugv-stage-b-final-source-9f84da1.zip'
    if sha(stage_b.read_bytes()) != ARCHIVE_SHA:
        raise RuntimeError('Stage B archive hash mismatch')
    if BUNDLE.exists() or ARCHIVE.exists():
        raise RuntimeError('Refuse to overwrite an existing D6.13 bundle')
    shutil.copytree(SOURCE, BUNDLE)
    overlays = {
        'frontend/auth/web_hmi/app.py': SOURCE / 'candidate/frontend/auth/web_hmi/app.py',
        'frontend/DAY 36/stage-d4/hmi_mission.py': SOURCE / 'candidate/frontend/DAY 36/stage-d4/hmi_mission.py',
        'owner/owner/stop_latch_test/hold_runner.py': SOURCE / 'candidate/owner/owner/stop_latch_test/hold_runner.py',
        'frontend/disarm_control/ipc.py': HERE / 'candidate/frontend/disarm_control/ipc.py',
        'frontend/disarm_control/gateway.py': HERE / 'candidate/frontend/disarm_control/gateway.py',
    }
    originals = {
        'frontend/disarm_control/ipc.py': HERE / 'baseline/frontend/disarm_control/ipc.py',
        'frontend/disarm_control/gateway.py': HERE / 'baseline/frontend/disarm_control/gateway.py',
    }
    for key, source in overlays.items():
        destination = BUNDLE / 'candidate' / key
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(lf(source.read_bytes(), key))
    for key, source in originals.items():
        destination = BUNDLE / 'original' / key
        destination.parent.mkdir(parents=True, exist_ok=True)
        data = lf(source.read_bytes(), key)
        expected = IPC_BEFORE if key.endswith('ipc.py') else GATEWAY_BEFORE
        if sha(data) != expected:
            raise RuntimeError(f'Baseline pin mismatch: {key}')
        destination.write_bytes(data)

    manifest = json.loads((BUNDLE / 'manifest.json').read_text(encoding='utf-8'))
    manifest['stage'] = 'D6.13'
    manifest['original']['frontend/disarm_control/ipc.py'] = IPC_BEFORE
    manifest['original']['frontend/disarm_control/gateway.py'] = GATEWAY_BEFORE
    for key in overlays:
        manifest['candidate'][key] = sha((BUNDLE / 'candidate' / key).read_bytes())
    manifest['dependencies'].pop('frontend/disarm_control/ipc.py')
    manifest['dependencies'].pop('frontend/disarm_control/gateway.py')
    (BUNDLE / 'manifest.json').write_bytes(lf((json.dumps(manifest, indent=2) + '\n').encode(), 'manifest.json'))

    file_manifest = json.loads((BUNDLE / 'FILE-MANIFEST.json').read_text(encoding='utf-8'))
    targets = []
    for key, before in sorted(manifest['original'].items()):
        source = 'DAY 41/stage-d613 candidate overlay' if key in overlays else 'DAY 38/stage-d612/bundle'
        targets.append({
            'path': key,
            'role': 'stage-b-replace' if before else 'runtime-add',
            'source': source,
            'before': before,
            'after': manifest['candidate'][key],
        })
    file_manifest['targets'] = targets
    file_manifest['dependencies'] = [
        {'path': key, 'sha256': digest, 'role': 'stage-b-unchanged'}
        for key, digest in sorted(manifest['dependencies'].items())
    ]
    (BUNDLE / 'FILE-MANIFEST.json').write_bytes(
        lf((json.dumps(file_manifest, indent=2) + '\n').encode(), 'FILE-MANIFEST.json'))

    installer = (BUNDLE / 'bundle.py').read_text(encoding='utf-8')
    installer = replace_block(installer, 'TARGETS', manifest['original'])
    installer = replace_block(installer, 'DEPENDENCIES', manifest['dependencies'])
    installer = installer.replace("/var/lib/ugv-day38-d612", "/var/lib/ugv-day41-d613")
    installer = installer.replace("b'user.ugv_d612'", "b'user.ugv_d613'")
    installer = installer.replace('d612-v1', 'd613-v1')
    (BUNDLE / 'bundle.py').write_bytes(lf(installer.encode(), 'bundle.py'))

    for name in ('INSTALL.md', 'ROLLBACK.md', 'OFFLINE-LINUX-ACCEPTANCE-RUNBOOK.md'):
        text = (BUNDLE / name).read_text(encoding='utf-8')
        text = text.replace('D6.12', 'D6.13').replace('d612', 'd613').replace('ugv-day38-d612', 'ugv-day41-d613')
        text = text.replace('user.ugv_d612', 'user.ugv_d613')
        (BUNDLE / name).write_bytes(lf(text.encode(), name))

    sums_path = BUNDLE / 'SHA256SUMS'
    if sums_path.exists():
        sums_path.unlink()
    files = sorted(path for path in BUNDLE.rglob('*') if path.is_file())
    sums = ''.join(f'{sha(path.read_bytes())}  {path.relative_to(BUNDLE).as_posix()}\n' for path in files)
    sums_path.write_bytes(lf(sums.encode(), 'SHA256SUMS'))

    files = sorted(path for path in BUNDLE.rglob('*') if path.is_file())
    with zipfile.ZipFile(ARCHIVE, 'w') as archive:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(BUNDLE).as_posix())
            info.date_time = (2026, 12, 12, 0, 0, 0)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, path.read_bytes())
    data = ARCHIVE.read_bytes()
    record = (
        f'size={len(data)}\n'
        f'sha256={sha(data)}\n'
        f'targets={len(manifest["original"])}\n'
        f'dependencies={len(manifest["dependencies"])}\n'
        f'bundle_files={len(files)}\n'
    )
    (HERE / 'PACKAGE-SHA256.txt').write_bytes(record.encode())
    print(record, end='')


if __name__ == '__main__':
    main()
