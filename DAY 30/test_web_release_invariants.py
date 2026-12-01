"""Offline: lease 350 ms, absolute WEB 15 s not extended by KEEP, CH8 stays 3 s."""
import unittest
from unittest.mock import Mock

from production_stop.bench_brake_link import BenchBrakeLink


class WebReleaseInvariants(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        reader = Mock()
        reader.clock.side_effect = lambda: self.now
        reader.heartbeat_safety_serial = 7
        self.link = BenchBrakeLink(
            reader, Mock(), Mock(), Mock(), lambda: {},
            inhibited=lambda: True, write=lambda fd, raw: len(raw),
            web_direct=True,
        )
        self.link.phase = 'BENCH_READY'
        self.link.ready_epoch = 7
        self.link.last_state = self.link.HOLD
        self.link.last_sent = self.now

    def test_lease_unchanged(self):
        self.assertEqual(self.link.LEASE, .350)

    def test_keep_does_not_extend_absolute_15s_window(self):
        self.link.accept_web_release('g1', 11)
        deadline = self.link.release_deadline
        self.assertAlmostEqual(deadline, 100.0 + 15.0)
        while self.now + .101 < deadline:
            self.now += .10
            self.assertTrue(self.link.keep_web_release('g1', 11, self.now))
            self.assertEqual(self.link.release_deadline, deadline)
        self.now = deadline + .01
        self.assertFalse(self.link.keep_web_release('g1', 11, self.now))
        self.assertEqual(self.link.fault_reason, 'BENCH_WEB_LEASE_LOST')

    def test_lost_keep_clamps_before_window_end(self):
        self.link.accept_web_release('g1', 11)
        self.now += .40  # > LEASE 350 ms without KEEP
        self.assertFalse(self.link.keep_web_release('g1', 11, self.now))
        self.assertEqual(self.link.fault_reason, 'BENCH_WEB_LEASE_LOST')
        self.assertLess(self.now, self.link.release_deadline or self.now + 1)

    def test_no_second_release_after_request(self):
        self.link.accept_web_release('g1', 11)
        self.assertEqual(
            self.link.web_release_blocker(self.now),
            'BRAKE_RELEASE_ALREADY_REQUESTED',
        )


if __name__ == '__main__':
    unittest.main()
