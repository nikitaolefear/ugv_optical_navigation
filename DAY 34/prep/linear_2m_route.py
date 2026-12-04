"""Prepare forward/back linear routes on the existing along-track axis.

Uses DAY 34 LinearMotionController + motion_gate. Pose must already be along-track
metres (optical along_of) or a mock s. No new frame transforms.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / 'patches' / 'linear-motion'))
sys.path.insert(0, str(HERE))

from linear_controller import LinearMotionController, PoseSample, VESC_DUTY_LIMIT  # noqa: E402
from motion_gate import GatedLinearMotion, LockSnapshot  # noqa: E402


def prepare_home_2m(*, cyclic_return: bool = True) -> dict:
    """HOME→2 m, optional return 2→0 without yaw flip."""
    ctl = LinearMotionController()
    points = [0.0, 2.0, 0.0] if cyclic_return else [0.0, 2.0]
    ctl.set_waypoints(points, cyclic=False)
    gate = GatedLinearMotion(ctl)
    # Dry planning tick in simulation (locks still closed).
    locks = LockSnapshot(hardware_repair_confirmed=False)
    cmd = gate.tick(PoseSample(s_m=0.0, yaw_rad=0.0, speed_m_s=0.0), locks)
    return dict(
        waypoints=points,
        vesc_duty_limit=VESC_DUTY_LIMIT,
        gated_note=cmd.note,
        duty_while_gated=cmd.duty,
        real_hardware=cmd.real_hardware,
        direction_policy='FORWARD/REVERSE from Δs and yaw; no 180° turn',
        pose_source='existing optical along_of / mock s — no new adapter',
    )


def simulate_unlocked_leg() -> dict:
    """Offline mock after repair flag: still SIM_ONLY (no TX)."""
    ctl = LinearMotionController()
    ctl.set_waypoints([0.0, 2.0, 0.0])
    ctl.start()
    gate = GatedLinearMotion(ctl)
    locks = LockSnapshot(
        stop_latch=False,
        movement_allowed=True,
        tx_enabled=False,
        armed=False,
        release_active=False,
        hardware_repair_confirmed=True,
    )
    snaps = []
    s = 0.0
    speed = 0.0
    for _ in range(120):
        cmd = gate.tick(PoseSample(s_m=s, yaw_rad=0.0, speed_m_s=speed), locks)
        speed = (cmd.duty / VESC_DUTY_LIMIT) * 0.5 if VESC_DUTY_LIMIT else 0.0
        s = s + speed * 0.1
        snaps.append(dict(s=round(s, 3), duty=cmd.duty, direction=cmd.direction.value,
                          note=cmd.note, phase=cmd.phase.value))
        if cmd.goal_reached and cmd.phase.value == 'HOLDING':
            break
    return dict(steps=len(snaps), final=snaps[-1] if snaps else None,
                sample=snaps[:5] + snaps[-3:])


def main() -> None:
    prep = prepare_home_2m(cyclic_return=True)
    sim = simulate_unlocked_leg()
    out = dict(prepare=prep, mock_after_repair_flag=sim)
    path = HERE / 'LINEAR-2M-ROUTE.json'
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print('WROTE', path)


if __name__ == '__main__':
    main()
