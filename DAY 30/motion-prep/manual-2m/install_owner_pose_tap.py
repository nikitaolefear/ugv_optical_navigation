"""Stage, install or roll back the two-file Owner pose-tap overlay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ASSETS = Path(__file__).resolve().parent
FILES = ('owner/stop_latch_test/externalnav.py', 'optical/owner_optical_worker.py')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checksums(root):
    return {name: digest(root / name) for name in FILES}


def stage(payload, bundle):
    expected = dict((name, sha) for sha, name in (line.split()
                    for line in (ASSETS / 'POSE-TAP-BASE.sha256').read_text().splitlines()))
    if checksums(payload) != expected:
        raise RuntimeError('Owner baseline changed; rebase the pose tap first')
    bundle.mkdir(mode=0o700)
    for name in FILES:
        for directory in ('original', 'candidate'):
            dest = bundle / directory / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(payload / name, dest)
    candidate = bundle / 'candidate'
    patch = ASSETS / 'owner-pose-tap.patch'
    for check in (['--check'], []):
        subprocess.run(['git', 'apply', *check, str(patch)], cwd=candidate, check=True)
    manifest = dict(payload=str(payload), original=expected, candidate=checksums(candidate))
    (bundle / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')


def require_stopped():
    output = subprocess.check_output(
        ['systemctl', 'show', 'ugv-hmi.service', '-p', 'ActiveState', '--value'], text=True)
    if output.strip() != 'inactive':
        raise RuntimeError('The approved maintenance window requires an inactive Owner')


def replace(origin, dest):
    if dest.is_symlink():
        raise RuntimeError(f'Unexpected symlink: {dest}')
    previous = dest.stat()
    fd, temporary = tempfile.mkstemp(dir=dest.parent, prefix='.pose-tap-')
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(origin.read_bytes())
            os.fchown(output.fileno(), previous.st_uid, previous.st_gid)
            os.fchmod(output.fileno(), previous.st_mode & 0o777)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, dest)
    finally:
        Path(temporary).unlink(missing_ok=True)


def apply(action, payload, bundle):
    if os.geteuid() != 0:
        raise RuntimeError('Install and rollback require sudo after approval')
    require_stopped()
    manifest = json.loads((bundle / 'manifest.json').read_text())
    if manifest['payload'] != str(payload):
        raise RuntimeError('Bundle belongs to a different Owner payload')
    before, after = ('original', 'candidate') if action == 'install' else ('candidate', 'original')
    if any(checksums(bundle / kind) != manifest[kind] for kind in (before, after)):
        raise RuntimeError('Staged file hash mismatch')
    if checksums(payload) != manifest[before]:
        raise RuntimeError('Live files differ from the expected starting state')
    changed = []
    try:
        for name in FILES:
            require_stopped()
            replace(bundle / after / name, payload / name)
            changed.append(name)
        if checksums(payload) != manifest[after]:
            raise RuntimeError('Installed file hash mismatch')
    except BaseException:
        for name in reversed(changed):
            require_stopped()
            replace(bundle / before / name, payload / name)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install', 'rollback'))
    parser.add_argument('--payload', type=Path, required=True)
    parser.add_argument('--bundle', type=Path, required=True)
    args = parser.parse_args()
    paths = (args.payload.resolve(strict=True), args.bundle.resolve())
    (stage if args.action == 'stage' else lambda root, bundle: apply(args.action, root, bundle))(*paths)
    print(f'{args.action}: {paths[1]}')


if __name__ == '__main__':
    main()
