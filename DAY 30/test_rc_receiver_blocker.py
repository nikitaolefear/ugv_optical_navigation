"""Offline: RC link gate must name SYS_STATUS RC_RECEIVER bit failures."""
import unittest
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from pymavlink.dialects.v20 import ardupilotmega as mav

from production_stop.bench_brake_link import BenchBrakeLink


class RcReceiverBlocker(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.sys = dict(at=self.now, present=65536, enabled=65536, health=65536)
        # RC-authority service mode still requires receiver health / fresh RC.
        self.params = {
            'UGVB_SERVICE': {'value': 1}, 'UGVB_APPLY_ONLY': {'value': 0},
            'UGVB_CH_APPLY': {'value': 999}, 'UGVB_CH_RELEASE': {'value': 2000},
            'RCMAP_THROTTLE': {'value': 3}, 'RC8_OPTION': {'value': 0},
            'RC3_TRIM': {'value': 1500}, 'RC3_DZ': {'value': 30}, 'RC_OPTIONS': {'value': 34},
            'MODE_CH': {'value': 0},
        }
        self.reader = SimpleNamespace(lock=RLock(), clock=lambda: self.now, heartbeat_safety_serial=0)
        self.disarm = Mock()
        self.disarm._heartbeat.side_effect = lambda now: (
            now, SimpleNamespace(base_mode=0, custom_mode=4), (1, 1), 1, 0)
        self.stop = Mock(storage_fault=False, committed_latch=True)
        self.stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
        self.stop.bench.disarm_pending.return_value = False
        self.link = BenchBrakeLink(
            self.reader, self.disarm, self.stop, mav.MAVLink(None, 255, 190),
            lambda: {'at': self.now, 'channels': {'3': 1500, '8': 999}},
            parameters=lambda: self.params,
            inhibited=lambda: True, write=lambda fd, raw: len(raw), web_direct=False,
            rc_interval_blocker=lambda: None,
            rc_health=lambda: dict(self.sys, at=self.now))

    def tick(self):
        self.now += .11
        self.sys['at'] = self.now
        self.link.observe_front('RELEASED', self.now)
        self.link.tick(None)

    def test_health_bit_named(self):
        self.sys['health'] = 0
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(self.link.wait_reason, 'BRAKE_RC_RECEIVER_HEALTH')

    def test_stale_rc_named(self):
        self.link.rc_snapshot = lambda: {'at': self.now - 1.0, 'channels': {'3': 1500}}
        self.tick()
        self.assertEqual(self.link.wait_reason, 'BRAKE_RC_SNAPSHOT_UNAVAILABLE')

    def test_ready_when_bits_ok(self):
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_READY')
        self.assertIsNone(self.link.wait_reason)


if __name__ == '__main__':
    unittest.main(verbosity=2)
