"""Rebuild DAY 35 stage-b-final-package source zip (Windows offline)."""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PKG = REPO / 'DAY 35' / 'stage-b-final-package'
SRC_NAME = 'ugv-stage-b-final-source-9f84da1'
SRC = PKG / SRC_NAME


def main() -> None:
    dst35 = SRC / 'DAY 35'
    dst35.mkdir(parents=True, exist_ok=True)
    for name in (
        'STAGE-B-FINAL-ACCEPTANCE.md',
        'STAGE-B-FINAL-INSTALLATION-RUNBOOK.md',
        'STAGE-B-FINAL-PACKAGE-MANIFEST.md',
        'STAGE-B-SOCKET-FIX-REPORT.md',
        'STAGE-B-SOCKET-FIX-TEST-RESULTS.md',
        'STAGE-B-SOCKET-DEFECT-REPORT.md',
        'STAGE-B-INSTALLATION-RUNBOOK.md',
    ):
        shutil.copyfile(REPO / 'DAY 35' / name, dst35 / name)

    meta = {
        'package_kind': 'stage_b_final_source',
        'original_accepted_sha': '58236aa3f0f9617b8a7638d08e29a661df0b56cf',
        'final_candidate_sha': '9f84da15a53db004148df1110a4a2f2b4f1400e6',
        'socket_fix_commit': '1afe34ae118b027355d00fa1041d34d0f7722c40',
        'staged_bundle': 'NOT_INCLUDED — requires Pi live baseline for bundle.py stage',
        'authority_sums': 'DAY 33/STAGE-B-SHA256SUMS (35 entries)',
    }
    (SRC / 'PACKAGE-IDENTITY.json').write_text(
        json.dumps(meta, indent=2) + '\n', encoding='utf-8')

    sums_path = SRC / 'SHA256SUMS'
    if sums_path.exists():
        sums_path.unlink()
    files = sorted(p for p in SRC.rglob('*') if p.is_file())
    lines = [
        f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(SRC).as_posix()}'
        for p in files
    ]
    sums_path.write_text('\n'.join(lines) + '\n', encoding='utf-8')

    zip_path = PKG / f'{SRC_NAME}.zip'
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SRC.rglob('*')):
            if path.is_file():
                zf.write(path, arcname=f'{SRC_NAME}/{path.relative_to(SRC).as_posix()}')

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    (PKG / 'SHA256SUMS').write_text(f'{digest}  {SRC_NAME}.zip\n', encoding='utf-8')
    (PKG / 'PACKAGE-README.txt').write_text(
        'Stage B final SOURCE package\n'
        f'Zip: {SRC_NAME}.zip\n'
        f'SHA256: {digest}\n'
        f'Size: {zip_path.stat().st_size} bytes\n'
        'Staged bundle: NOT INCLUDED (run bundle.py stage on Pi)\n'
        'Live install: BLOCKED\n',
        encoding='utf-8')
    print(digest)
    print(zip_path.stat().st_size)
    print(len(lines))


if __name__ == '__main__':
    main()
