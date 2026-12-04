"""Offline: isolated WEB RELEASE absolute window is 15 s; CH8 stays 3 s."""
import unittest
from unittest.mock import Mock

from production_stop.bench_brake_link import BenchBrakeLink


def _link(*, web_direct=False, web_confirm=False):
    reader = Mock()
    reader.clock.return_value = 10.0
    reader.heartbeat_safety_serial = 1
    return BenchBrakeLink(
        reader, Mock(), Mock(), Mock(), lambda: {},
        inhibited=lambda: True, write=lambda fd, raw: len(raw),
        web_direct=web_direct, web_confirm=web_confirm,
    )


class WebReleaseWindowTests(unittest.TestCase):
    def test_web_direct_uses_15s_absolute_window(self):
        link = _link(web_direct=True)
        self.assertEqual(link.release_s, 15.0)
        self.assertEqual(link.LEASE, .350)
        self.assertEqual(link.wire_name, b'UGVWEBBR01')

    def test_ch8_service_keeps_3s_window(self):
        link = _link(web_direct=False)
        self.assertEqual(link.release_s, 3.0)
        self.assertEqual(link.LEASE, .350)
        self.assertEqual(link.wire_name, b'UGVBENCH01')

    def test_web_confirm_keeps_3s_window(self):
        link = _link(web_confirm=True)
        self.assertEqual(link.release_s, 3.0)

    def test_mutating_web_direct_switches_window(self):
        link = _link(web_direct=False)
        self.assertEqual(link.release_s, 3.0)
        link.web_direct = True
        self.assertEqual(link.release_s, 15.0)

    def test_accept_web_release_deadline_matches_window(self):
        link = _link(web_direct=True)
        link.accept_web_release('req', 11)
        self.assertAlmostEqual(link.confirm_deadline, 10.0 + 15.0)
        self.assertAlmostEqual(link.release_deadline, 10.0 + 15.0)

    def test_ch8_accept_stays_3s(self):
        link = _link(web_confirm=True)
        link.accept_web_release('req')
        self.assertAlmostEqual(link.confirm_deadline, 10.0 + 3.0)
        self.assertIsNone(link.release_deadline)


if __name__ == '__main__':
    unittest.main()
