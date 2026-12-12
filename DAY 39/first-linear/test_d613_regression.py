"""Regression checks for the independent D6.12 motion defects. Mock sink only."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from mission_backend import MissionBackend, MissionRejected
from production_motion import ProductionMotionAdapter, admitted_forward


def owner():
    return SimpleNamespace(stop_latch=True, movement_allowed=False)


class D613MotionRegression(unittest.TestCase):
    def test_stop_and_reverse_simultaneously(self):
        adapter = ProductionMotionAdapter(owner())
        first = adapter.step(admitted_forward())
        self.assertGreater(first['sink_duty'], 0.0)
        stopped = adapter.step(admitted_forward(direction='REVERSE', stop=True, requested_duty=-0.01))
        self.assertEqual(stopped['reason'], 'STOP')
        self.assertEqual(stopped['sink_duty'], 0.0)
        again = adapter.step(admitted_forward(direction='REVERSE', requested_duty=-0.01))
        self.assertEqual(again['sink_duty'], 0.0)
        self.assertIn('NO_AUTOMATIC_RESUME', again['blocks'])
        self.assertFalse(again['auto_resume'])

    def test_permission_loss_and_recovery(self):
        adapter = ProductionMotionAdapter(owner())
        self.assertGreater(adapter.step(admitted_forward())['sink_duty'], 0.0)
        lost = adapter.step(admitted_forward(movement_permission=False))
        self.assertEqual(lost['reason'], 'MOVEMENT_PERMISSION')
        self.assertEqual(lost['sink_duty'], 0.0)
        restored = adapter.step(admitted_forward(movement_permission=True))
        self.assertEqual(restored['sink_duty'], 0.0)
        self.assertIn('NO_AUTOMATIC_RESUME', restored['blocks'])
        fresh = ProductionMotionAdapter(owner())
        self.assertGreater(fresh.step(admitted_forward())['sink_duty'], 0.0)

    def test_existing_incompatible_waypoint_4m(self):
        current = owner()
        backend = MissionBackend()
        backend.attach_owner(current)
        backend.controller.set_waypoints([4.0], cyclic=False)
        with self.assertRaises(MissionRejected):
            ProductionMotionAdapter(current)
        self.assertEqual(backend.controller.waypoints, [4.0])
        self.assertEqual(backend.sink.duty, 0.0)

    def test_brake_physical_unknown(self):
        adapter = ProductionMotionAdapter(owner())
        view = adapter.step(admitted_forward(brake_physical='UNKNOWN'))
        self.assertEqual(view['reason'], 'BRAKE_READINESS')
        self.assertEqual(view['sink_duty'], 0.0)
        self.assertEqual(view['brake_physical'], 'UNKNOWN')
        self.assertEqual(view['published_bytes'], 0)
        pwm = ProductionMotionAdapter(owner()).step(admitted_forward(
            brake_physical='READY', brake_observation='PWM', pwm_is_proof=True))
        self.assertEqual(pwm['sink_duty'], 0.0)
        self.assertEqual(pwm['reason'], 'BRAKE_READINESS')


if __name__ == '__main__':
    unittest.main()
