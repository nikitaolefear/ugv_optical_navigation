"""Targeted offline tests for bidirectional linear motion (mock only)."""
from __future__ import annotations

import math
import unittest

from linear_controller import (
    Direction,
    LinearMotionController,
    Phase,
    PoseSample,
    VESC_DUTY_LIMIT,
    parse_waypoint_text,
)
from linear_simulator import LinearSimulator


class LinearControllerTests(unittest.TestCase):
    def test_forward_and_reverse_without_yaw_flip(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 8.0])
        ctl.start()
        # At s=0, yaw=0 → need FORWARD to reach 8.
        cmd = ctl.tick(PoseSample(0.0, yaw_rad=0.0, speed_m_s=0.0))
        self.assertEqual(cmd.direction, Direction.FORWARD)
        self.assertGreater(cmd.duty, 0.0)
        self.assertLessEqual(cmd.duty, VESC_DUTY_LIMIT)
        # Near end of leg approaching 8 from above requires REVERSE, yaw stays 0.
        ctl.index = 0
        ctl.set_waypoints([0.0])
        ctl.start()
        cmd = ctl.tick(PoseSample(3.0, yaw_rad=0.0, speed_m_s=0.0))
        self.assertEqual(cmd.direction, Direction.REVERSE)
        self.assertLess(cmd.duty, 0.0)
        self.assertGreaterEqual(cmd.duty, -VESC_DUTY_LIMIT)

    def test_duty_never_exceeds_vesc_2_percent(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 100.0])
        ctl.start()
        cmd = ctl.tick(PoseSample(0.0, speed_m_s=0.0))
        self.assertLessEqual(abs(cmd.duty), VESC_DUTY_LIMIT)

    def test_deceleration_near_target(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 5.0])
        ctl.start()
        far = ctl.tick(PoseSample(0.0, speed_m_s=0.0))
        near = ctl.tick(PoseSample(4.7, speed_m_s=0.0))
        self.assertGreater(abs(far.duty), abs(near.duty))

    def test_arrival_and_hold(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([2.0])
        ctl.start()
        cmd = ctl.tick(PoseSample(2.0, speed_m_s=0.0))
        self.assertTrue(cmd.goal_reached)
        self.assertEqual(cmd.phase, Phase.HOLDING)
        self.assertEqual(cmd.duty, 0.0)

    def test_mixed_sequence_0_8_3_10_0(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 8.0, 3.0, 10.0, 0.0])
        ctl.start()
        # Already at first point → advance to 8, then arrive at 8 → next is 3.
        ctl.tick(PoseSample(0.0, speed_m_s=0.0))
        cmd = ctl.tick(PoseSample(8.0, speed_m_s=0.0))
        self.assertEqual(cmd.waypoints[cmd.waypoint_index], 3.0)

    def test_direction_change_requires_stop(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([5.0])
        ctl.start()
        ctl.tick(PoseSample(0.0, speed_m_s=0.0))  # FORWARD toward 5
        self.assertEqual(ctl.direction, Direction.FORWARD)
        # Retarget behind while still moving → must HOLD before REVERSE.
        ctl.waypoints = [0.0]
        ctl.index = 0
        ctl.phase = Phase.RUNNING
        cmd = ctl.tick(PoseSample(4.0, speed_m_s=0.2))
        self.assertEqual(cmd.direction, Direction.HOLD)
        self.assertEqual(cmd.note, 'WAIT_STOP_BEFORE_REVERSAL')

    def test_cyclic_ab(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 10.0], cyclic=True)
        ctl.start()
        ctl.tick(PoseSample(0.0, speed_m_s=0.0))
        cmd = ctl.tick(PoseSample(10.0, speed_m_s=0.0))
        self.assertTrue(cmd.cyclic)
        self.assertEqual(cmd.phase, Phase.RUNNING)
        self.assertEqual(cmd.waypoint_index, 0)

    def test_stop_blocks_motion(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 5.0])
        ctl.start()
        ctl.stop()
        cmd = ctl.tick(PoseSample(1.0, speed_m_s=0.0))
        self.assertEqual(cmd.duty, 0.0)
        self.assertEqual(cmd.phase, Phase.STOPPED)

    def test_parse_waypoints(self):
        self.assertEqual(parse_waypoint_text('0 → 8 → 3 → 10 → 0'), [0.0, 8.0, 3.0, 10.0, 0.0])

    def test_yaw_pi_flips_body_forward_mapping(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([5.0])
        ctl.start()
        # Facing -s; to increase s need REVERSE body thrust.
        cmd = ctl.tick(PoseSample(0.0, yaw_rad=math.pi, speed_m_s=0.0))
        self.assertEqual(cmd.direction, Direction.REVERSE)


class LinearSimulatorTests(unittest.TestCase):
    def test_sim_runs_sequence_offline(self):
        sim = LinearSimulator(clock=lambda: 0.0)
        snaps = []

        # Manual clock stepping
        t = [0.0]

        def clock():
            return t[0]

        sim = LinearSimulator(clock=clock)
        sim.configure('0, 2', cyclic=False)
        snap = sim.command({'action': 'start', 'confirmed': True, 'revision': sim.revision,
                            'request_id': 'r1'})
        self.assertEqual(snap['state'], 'MOVING')
        self.assertFalse(snap['real_hardware'])
        self.assertFalse(snap['externalnav_tx'])
        self.assertEqual(snap['vesc_duty_limit'], VESC_DUTY_LIMIT)
        # Advance simulated time until complete or timeout.
        for i in range(200):
            t[0] += 0.1
            snap = sim.snapshot()
            snaps.append(snap)
            if snap['state'] == 'COMPLETE':
                break
        self.assertEqual(snap['state'], 'COMPLETE')
        self.assertTrue(snap['goal_reached'])
        self.assertLessEqual(abs(snap['duty_cmd']), VESC_DUTY_LIMIT)
        # Saw both directions somewhere if overshoot path — at least FORWARD.
        self.assertTrue(any(s['direction'] == 'FORWARD' for s in snaps))

    def test_sim_reverse_leg(self):
        t = [0.0]
        sim = LinearSimulator(clock=lambda: t[0])
        sim.command({'action': 'set_pose', 's_m': 8.0, 'revision': sim.revision, 'request_id': 'p'})
        sim.configure('3')
        sim.command({'action': 'start', 'confirmed': True, 'revision': sim.revision, 'request_id': 's'})
        directions = set()
        for _ in range(150):
            t[0] += 0.1
            snap = sim.snapshot()
            directions.add(snap['direction'])
            if snap['state'] == 'COMPLETE':
                break
        self.assertIn('REVERSE', directions)
        self.assertAlmostEqual(snap['position_m'], 3.0, delta=0.15)


if __name__ == '__main__':
    unittest.main()
