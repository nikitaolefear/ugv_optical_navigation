"""Practical optical 2 m scenario card (HOME → 2.00 m) using existing limits.

Does not install pose-tap, does not enable ExternalNav TX, does not move the rover.
"""
from __future__ import annotations

import json
from pathlib import Path

# Limits copied from DAY 30 motion-prep/manual-2m/analyze_manual_2m.LIMITS / ACCEPTANCE.md
LIMITS = dict(
    along_error_m=0.10,
    cross_track_m=0.10,
    yaw_drift_deg=5.0,
    max_gap_s=0.2,
    same_frame_jump_m=0.10,
)
CHECKPOINTS_M = (0.0, 0.5, 1.0, 1.5, 2.0)
ROUTE = 'LOCAL_HOME_NORTH · HOME → 2.00 m · DO_SET_REVERSE=0 · max 0.10 m/s'


def card() -> dict:
    vendor = Path(__file__).resolve().parent / 'vendor' / 'manual-2m'
    return dict(
        title='Optical / manual 2 m (observe-first)',
        route=ROUTE,
        checkpoints_m=list(CHECKPOINTS_M),
        limits=LIMITS,
        tools=dict(
            analyzer=str(vendor / 'analyze_manual_2m.py'),
            acceptance=str(vendor / 'ACCEPTANCE.md'),
            dynamic_doc=str(vendor / 'DYNAMIC-2M.md'),
            unittest=str(vendor / 'test_manual_2m.py'),
            day32_readiness='DAY 32/OPTICAL-2M-READINESS.md',
            day27_scenario='DAY 27/mvp-ekf3-xy/first-run/SCENARIO-2M.md',
        ),
        preconditions=[
            'POST-HARDWARE-RECOVERY physical confirm complete',
            'Stage A HOLD-only ready=true (check_hold_only)',
            'VESC C/D isolation confirmed',
            'Pose-tap / Owner optical observe-only: tx_enabled=false, sent=0',
            'Separate operator admission for any rolling / brake release',
        ],
        operator_steps=[
            'Mark physical refs 0 / 0.5 / 1.0 / 1.5 / 2.0 m along corridor',
            'Start optical record (Owner pose.csv fields rover_world_x/y/yaw)',
            'Operator checkpoints.csv at each mark',
            'Stop record; run analyze_manual_2m → SECTION_CANDIDATE or FAIL',
            'Do not open confirmed_sections without operator decision',
        ],
        forbidden=[
            'ARM', 'ExternalNav TX on', 'rewrite ArUco/EKF', 'install on Pi from this prep package',
        ],
    )


def main() -> None:
    data = card()
    out = Path(__file__).resolve().parent / 'OPTICAL-2M-CARD.json'
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(data, ensure_ascii=False, indent=2))
    print('WROTE', out)


if __name__ == '__main__':
    main()
