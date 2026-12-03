"""Offline tests for post-repair prep helpers."""
from __future__ import annotations

import math
import unittest

from along_track import along_of, axis_from_endpoints, yaw_rad_from_deg
from motion_gate import GatedLinearMotion, LockSnapshot
from linear_2m_route import prepare_home_2m

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'patches' / 'linear-motion'))
from linear_controller import LinearMotionController, PoseSample  # noqa: E402


class PrepTests(unittest.TestCase):
    def test_along_track_matches_manual_2m_convention(self):
        p0 = dict(x=0.0, y=0.0)
        p1 = dict(x=2.0, y=0.0)
        axis = axis_from_endpoints(p0, p1)
        self.assertIsNotNone(axis)
        self.assertAlmostEqual(along_of(dict(x=1.0, y=0.1), p0, axis), 1.0, places=6)

    def test_gate_blocks_without_repair(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 2.0])
        ctl.start()
        gate = GatedLinearMotion(ctl)
        cmd = gate.tick(PoseSample(0.0, 0.0, 0.0), LockSnapshot(hardware_repair_confirmed=False,
                                                                  stop_latch=False,
                                                                  movement_allowed=True))
        self.assertEqual(cmd.duty, 0.0)
        self.assertTrue(cmd.note.startswith('GATED:'))
        self.assertFalse(cmd.real_hardware)

    def test_gate_blocks_stop_latch(self):
        ctl = LinearMotionController()
        ctl.set_waypoints([0.0, 2.0])
        ctl.start()
        gate = GatedLinearMotion(ctl)
        cmd = gate.tick(PoseSample(0.0, 0.0, 0.0), LockSnapshot(
            stop_latch=True, movement_allowed=True, hardware_repair_confirmed=True))
        self.assertEqual(cmd.duty, 0.0)
        self.assertIn('STOP', cmd.note)

    def test_prepare_home_2m(self):
        prep = prepare_home_2m(cyclic_return=True)
        self.assertEqual(prep['waypoints'], [0.0, 2.0, 0.0])
        self.assertEqual(prep['duty_while_gated'], 0.0)
        self.assertEqual(prep['vesc_duty_limit'], 0.02)

    def test_yaw_helper(self):
        self.assertAlmostEqual(yaw_rad_from_deg(180.0), math.pi, places=6)


if __name__ == '__main__':
    unittest.main()
