"""Offline: WEB authority must not require ELRS; RC authority keeps receiver gates."""
import unittest
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from pymavlink.dialects.v20 import ardupilotmega as mav

from production_stop.bench_brake_link import BenchBrakeLink


def _link(web_direct, *, rc=None, health=None, params=None, interval='VERIFIED', now=10.0):
    params = params or {
        'UGVB_SERVICE': {'value': 2 if web_direct else 1},
        'UGVB_APPLY_ONLY': {'value': 0},
        'UGVB_CH_APPLY': {'value': 999}, 'UGVB_CH_RELEASE': {'value': 2000},
        'RCMAP_THROTTLE': {'value': 3}, 'RC8_OPTION': {'value': 0},
        'RC3_TRIM': {'value': 1500}, 'RC3_DZ': {'value': 30}, 'RC_OPTIONS': {'value': 34},
        'MODE_CH': {'value': 0},
    }
    reader = SimpleNamespace(lock=RLock(), clock=lambda: now, heartbeat_safety_serial=0)
    disarm = Mock()
    disarm._heartbeat.side_effect = lambda t: (
        t, SimpleNamespace(base_mode=0, custom_mode=4), (1, 1), 1, 0)
    stop = Mock(storage_fault=False, committed_latch=True)
    stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
    stop.bench.disarm_pending.return_value = False
    if rc is None and not web_direct:
        rc = {'at': now, 'channels': {'3': 1500, '8': 999}}
    if health is None and not web_direct:
        health = dict(at=now, present=65536, enabled=65536, health=65536)
    link = BenchBrakeLink(
        reader, disarm, stop, mav.MAVLink(None, 255, 190),
        lambda: rc,
        parameters=lambda: params,
        inhibited=lambda: True,
        write=lambda fd, raw: len(raw),
        web_direct=web_direct,
        rc_interval_blocker=lambda: (None if interval == 'VERIFIED'
                                     else 'BRAKE_RC_INTERVAL_' + interval),
        rc_health=lambda: health)
    return link, reader, params


class WebWithoutElrs(unittest.TestCase):
    def test_web_ready_without_rc_snapshot_or_health(self):
        link, reader, _ = _link(True, rc=None, health=None)
        now = reader.clock()
        link.observe_front('RELEASED', now)
        link.tick(None)
        self.assertEqual(link.phase, 'BENCH_READY')
        self.assertIsNone(link.wait_reason)

    def test_web_ignores_rc_interval_and_receiver_health(self):
        link, reader, _ = _link(
            True, rc=None,
            health=dict(at=10.0, present=65536, enabled=65536, health=0),
            interval='GET_SENT')
        link.observe_front('RELEASED', reader.clock())
        link.tick(None)
        self.assertEqual(link.phase, 'BENCH_READY')

    def test_web_still_needs_override_ban_bit(self):
        params = {
            'UGVB_SERVICE': {'value': 2}, 'UGVB_APPLY_ONLY': {'value': 0},
            'UGVB_CH_APPLY': {'value': 999}, 'UGVB_CH_RELEASE': {'value': 2000},
            'RC_OPTIONS': {'value': 0},
        }
        link, reader, _ = _link(True, rc=None, health=None, params=params)
        link.observe_front('RELEASED', reader.clock())
        link.tick(None)
        self.assertEqual(link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(link.wait_reason, 'BRAKE_WEB_PROFILE_UNVERIFIED')


class RcKeepsReceiverGates(unittest.TestCase):
    def test_rc_blocked_by_receiver_health(self):
        link, reader, params = _link(
            False,
            health=dict(at=10.0, present=65536, enabled=65536, health=0))
        params['UGVB_SERVICE'] = {'value': 1}
        link.observe_front('RELEASED', reader.clock())
        link.tick(None)
        self.assertEqual(link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(link.wait_reason, 'BRAKE_RC_RECEIVER_HEALTH')

    def test_rc_blocked_by_interval(self):
        link, reader, params = _link(False, interval='SET_SENT')
        params['UGVB_SERVICE'] = {'value': 1}
        link.observe_front('RELEASED', reader.clock())
        link.tick(None)
        self.assertEqual(link.wait_reason, 'BRAKE_RC_INTERVAL_SET_SENT')


if __name__ == '__main__':
    unittest.main(verbosity=2)
