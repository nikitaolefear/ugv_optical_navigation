"""Critical offline checks for the first forward run. No hardware."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

from production_motion import (
    TARGET_M,
    ProductionMotionAdapter,
    admitted_forward,
    panel_lines,
)
from mission_backend import MissionRejected


def owner():
    return SimpleNamespace(stop_latch=True, movement_allowed=False)


class FirstLinearTests(unittest.TestCase):
    def test_real_output_disabled_by_default(self):
        adapter = ProductionMotionAdapter(owner())
        self.assertFalse(adapter.real_output_enabled)
        with self.assertRaises(MissionRejected):
            adapter.enable_real_output()
        self.assertFalse(adapter.real_output_enabled)
        view = adapter.step(admitted_forward())
        self.assertFalse(view['real_output_enabled'])
        self.assertEqual(view['published_bytes'], 0)

    def test_missing_admission(self):
        adapter = ProductionMotionAdapter(owner())
        view = adapter.step(admitted_forward(operator_admission=False))
        self.assertIn('MISSING_ADMISSION', view['blocks'])
        self.assertEqual(view['sink_duty'], 0.0)

    def test_stop_and_no_resume(self):
        adapter = ProductionMotionAdapter(owner())
        adapter.step(admitted_forward())
        stopped = adapter.step(admitted_forward(stop=True))
        self.assertEqual(stopped['reason'], 'STOP')
        self.assertEqual(stopped['sink_duty'], 0.0)
        again = adapter.step(admitted_forward())
        self.assertIn('NO_AUTOMATIC_RESUME', again['blocks'])
        self.assertEqual(again['sink_duty'], 0.0)
        self.assertFalse(again['auto_resume'])

    def test_inhibit(self):
        view = ProductionMotionAdapter(owner()).step(admitted_forward(inhibit=True))
        self.assertEqual(view['reason'], 'INHIBIT')
        self.assertEqual(view['sink_duty'], 0.0)

    def test_invalid_brake_state(self):
        view = ProductionMotionAdapter(owner()).step(admitted_forward(brake_state='PWM'))
        self.assertEqual(view['reason'], 'INVALID_BRAKE_STATE')
        self.assertEqual(view['brake_physical'], 'UNKNOWN')
        self.assertEqual(view['sink_duty'], 0.0)

    def test_stale_heartbeat(self):
        view = ProductionMotionAdapter(owner()).step(admitted_forward(heartbeat_fresh=False))
        self.assertEqual(view['reason'], 'STALE_HEARTBEAT')
        self.assertEqual(view['sink_duty'], 0.0)

    def test_stale_optical_pose(self):
        view = ProductionMotionAdapter(owner()).step(admitted_forward(pose_fresh=False))
        self.assertEqual(view['reason'], 'STALE_OPTICAL_POSE')
        self.assertEqual(view['sink_duty'], 0.0)

    def test_unverified_alignment(self):
        view = ProductionMotionAdapter(owner()).step(admitted_forward(alignment_verified=False))
        self.assertEqual(view['reason'], 'UNVERIFIED_ALIGNMENT')
        self.assertEqual(view['sink_duty'], 0.0)

    def test_forward_only_and_publish_writes_nothing(self):
        captured = bytearray()

        class Link:
            def write(self, payload):
                captured.extend(payload)

        adapter = ProductionMotionAdapter(owner())
        view = adapter.step(admitted_forward(fd=Link(), s_m=0.2))
        self.assertEqual(view['phase'], 'forward')
        self.assertGreater(view['sink_duty'], 0.0)
        self.assertLessEqual(view['sink_duty'], 0.02)
        self.assertEqual(captured, bytearray())
        self.assertEqual(view['published_bytes'], 0)
        self.assertFalse(any(duty < 0 or duty > 0.02 for duty in adapter.sink.writes))

    def test_reverse_rejected(self):
        adapter = ProductionMotionAdapter(owner())
        view = adapter.step(admitted_forward(direction='REVERSE', requested_duty=-0.02))
        self.assertEqual(view['reason'], 'REVERSE_BLOCKED')
        self.assertEqual(view['sink_duty'], 0.0)
        self.assertFalse(any(duty < 0 for duty in adapter.sink.writes))

    def test_completion_at_target_without_physical_brake(self):
        adapter = ProductionMotionAdapter(owner())
        view = adapter.step(admitted_forward(s_m=TARGET_M))
        self.assertEqual(view['phase'], 'complete')
        self.assertEqual(view['sink_duty'], 0.0)
        self.assertEqual(view['brake_physical'], 'UNKNOWN')
        self.assertIn('не підтверджена', view['result'])
        again = adapter.step(admitted_forward(s_m=TARGET_M))
        self.assertEqual(again['sink_duty'], 0.0)
        self.assertFalse(again['auto_resume'])

    def test_timeout(self):
        adapter = ProductionMotionAdapter(owner())
        view = adapter.step(admitted_forward(elapsed_s=180.1))
        self.assertEqual(view['reason'], 'TIMEOUT')
        self.assertEqual(view['sink_duty'], 0.0)
        self.assertEqual(adapter.step(admitted_forward())['sink_duty'], 0.0)

    def test_panel_hides_coordinates(self):
        adapter = ProductionMotionAdapter(owner())
        adapter.step(admitted_forward(stop=True))
        lines = panel_lines({'along_m': 0.4}, adapter)
        self.assertEqual(lines['target_distance'], 'Цільова дистанція: 2.0 м')
        self.assertIn('Пройдена дистанція', lines['traveled_distance'])
        self.assertIn('STOP', lines['stop_state'])
        blob = ' '.join(lines.values()).lower()
        self.assertNotIn('yaw', blob)
        for key in lines:
            self.assertNotIn(key, ('x', 'y', 'yaw'))

    def test_single_owner(self):
        first = owner()
        adapter = ProductionMotionAdapter(first)
        with self.assertRaises(MissionRejected):
            ProductionMotionAdapter(first)
        self.assertIs(first.motion_adapter, adapter)
        self.assertIs(first.mission_backend, adapter.backend)
        second = ProductionMotionAdapter(owner())
        self.assertIsNot(second.owner, adapter.owner)
        self.assertFalse(hasattr(adapter, 'serial'))


if __name__ == '__main__':
    unittest.main()
