"""Offline: BENCH_WAIT_APPLY must expose the unmet ready condition (no RELEASE)."""
import unittest
from threading import RLock
from types import SimpleNamespace
from unittest.mock import Mock

from pymavlink.dialects.v20 import ardupilotmega as mav

from production_stop.bench_brake_link import BenchBrakeLink


class WaitApplyDiagnostics(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.pwm = 999
        self.throttle = 1500
        self.inhibit = True
        self.rc_ok = True
        self.params = {
            'UGVB_SERVICE': {'value': 2}, 'UGVB_APPLY_ONLY': {'value': 0},
            'UGVB_CH_APPLY': {'value': 999}, 'UGVB_CH_RELEASE': {'value': 2000},
            'RCMAP_THROTTLE': {'value': 3}, 'RC8_OPTION': {'value': 0},
            'RC3_TRIM': {'value': 1500}, 'RC3_DZ': {'value': 30}, 'RC_OPTIONS': {'value': 2},
            'MODE_CH': {'value': 0},
        }
        self.rc_interval = 'VERIFIED'
        self.reader = SimpleNamespace(lock=RLock(), clock=lambda: self.now, heartbeat_safety_serial=0)
        self.disarm = Mock()
        self.disarm._heartbeat.side_effect = lambda now: (
            now, SimpleNamespace(base_mode=0, custom_mode=4), (1, 1), 1, 0)
        self.stop = Mock(storage_fault=False, committed_latch=True)
        self.stop.core.snapshot.return_value = SimpleNamespace(stop_latch=True)
        self.stop.bench.disarm_pending.return_value = False
        self.packets = []
        self.link = BenchBrakeLink(
            self.reader, self.disarm, self.stop, mav.MAVLink(None, 255, 190),
            lambda: {'at': self.now, 'channels': {'3': self.throttle, '8': self.pwm}},
            parameters=lambda: self.params,
            inhibited=lambda: self.inhibit, write=self.write, web_direct=True,
            rc_interval_blocker=lambda: (None if self.rc_interval == 'VERIFIED'
                                         else 'BRAKE_RC_INTERVAL_' + self.rc_interval),
            rc_health=lambda: dict(at=self.now, present=65536, enabled=65536,
                                   health=65536 if self.rc_ok else 0))

    def write(self, fd, raw):
        packet, = mav.MAVLink(None).parse_buffer(raw)
        self.packets.append(packet.value)
        return len(raw)

    def tick(self, elapsed=.11):
        self.now += elapsed
        self.link.observe_front('RELEASED', self.now)
        self.link.tick(None)

    def test_wait_apply_names_unread_service(self):
        del self.params['UGVB_SERVICE']
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_WAIT_APPLY')
        self.assertEqual(self.link.wait_reason, 'BRAKE_UGVB_SERVICE_UNREAD')
        self.assertIsNone(self.link.fault_reason)

    def test_wait_apply_names_service_mismatch(self):
        self.params['UGVB_SERVICE'] = {'value': 0}
        self.tick()
        self.assertEqual(self.link.wait_reason, 'BRAKE_UGVB_SERVICE_MISMATCH')

    def test_web_direct_ignores_rc_interval_pending(self):
        # WEB_ONLY must not require ELRS RC interval verification.
        self.rc_interval = 'GET_SENT'
        self.rc_ok = False
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_READY')
        self.assertIsNone(self.link.wait_reason)

    def test_wait_apply_names_gpio(self):
        self.now += .11
        self.link.tick(None)  # no observe_front
        self.assertEqual(self.link.wait_reason, 'BENCH_GPIO_UNAVAILABLE')

    def test_ready_clears_wait_reason(self):
        self.tick()
        self.assertEqual(self.link.phase, 'BENCH_READY')
        self.assertIsNone(self.link.wait_reason)

    def test_web_brake_status_exposes_ready_blocker(self):
        from production_stop.owner_bridge import OwnerProductionStop
        del self.params['UGVB_SERVICE']
        self.tick()
        owner = OwnerProductionStop.__new__(OwnerProductionStop)
        owner.brake = self.link
        status = OwnerProductionStop._web_brake_status(owner, self.now)
        self.assertEqual(status['permit'], 'BENCH_WAIT_APPLY')
        self.assertEqual(status['ready_blocker'], 'BRAKE_UGVB_SERVICE_UNREAD')
        self.assertEqual(status['mode'], 'WEB')
        self.link.phase = 'BENCH_READY'
        self.link.wait_reason = None
        status = OwnerProductionStop._web_brake_status(owner, self.now)
        self.assertIsNone(status['ready_blocker'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
