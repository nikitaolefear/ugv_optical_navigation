"""Verify offline prep inventory is present (no Pi access)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
REQUIRED = [
    HERE / 'vendor' / 'manual-2m' / 'analyze_manual_2m.py',
    HERE / 'vendor' / 'manual-2m' / 'ACCEPTANCE.md',
    HERE / 'vendor' / 'manual-2m' / 'DYNAMIC-2M.md',
    HERE / 'vendor' / 'manual-2m' / 'test_manual_2m.py',
    HERE / 'vendor' / 'integration' / 'PRACTICAL-START.md',
    HERE / 'vendor' / 'integration' / 'POST-HARDWARE-RECOVERY.md',
    HERE / 'vendor' / 'hold-only-recovery' / 'check_hold_only.py',
    HERE.parents[0] / 'patches' / 'linear-motion' / 'linear_controller.py',
    HERE.parents[0] / 'patches' / 'linear-motion' / 'linear_simulator.py',
    REPO / 'DAY 33' / 'PRACTICAL-STAGE-SEQUENCE.md',
    REPO / 'DAY 32' / 'OPTICAL-2M-READINESS.md',
]
STAGE_B = '58236aa3f0f9617b8a7638d08e29a661df0b56cf'


def main() -> int:
    missing = [str(p) for p in REQUIRED if not p.is_file()]
    print('INVENTORY_MISSING', len(missing))
    for m in missing:
        print(' ', m)
    try:
        subprocess.check_output(['git', 'cat-file', '-t', STAGE_B], cwd=REPO)
        print('STAGE_B_SHA', STAGE_B, 'OK')
        stage_ok = True
    except subprocess.CalledProcessError:
        print('STAGE_B_SHA', STAGE_B, 'MISSING')
        stage_ok = False
    # Run linear unit tests
    linear = HERE.parents[0] / 'patches' / 'linear-motion'
    r = subprocess.run([sys.executable, '-m', 'unittest', 'test_linear_controller.py'],
                       cwd=linear, capture_output=True, text=True)
    print('LINEAR_TESTS', 'PASS' if r.returncode == 0 else 'FAIL')
    if r.returncode != 0:
        print(r.stderr[-500:])
    # Optical analyzer unittest (stdlib)
    opt = HERE / 'vendor' / 'manual-2m'
    r2 = subprocess.run([sys.executable, '-m', 'unittest', 'test_manual_2m'],
                        cwd=opt, capture_output=True, text=True)
    print('OPTICAL_2M_TESTS', 'PASS' if r2.returncode == 0 else 'FAIL', (r2.stderr or r2.stdout)[-300:])
    ok = not missing and stage_ok and r.returncode == 0 and r2.returncode == 0
    print('PREP_VERIFY', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
