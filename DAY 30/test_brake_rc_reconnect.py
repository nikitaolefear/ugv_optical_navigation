"""Targeted offline checks for the isolated Owner RC interval handshake."""
from threading import RLock
from types import SimpleNamespace
import unittest

from pymavlink.dialects.v20 import ardupilotmega as mav

from stop_latch_test.diagnostics import Diagnostics


class BrakeRCIntervalTests(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.reader = SimpleNamespace(
            clock=lambda: self.now, lock=RLock(), state='READING', source=(1, 1),
            heartbeat_safety_serial=1,
            messages={'HEARTBEAT': (self.now, SimpleNamespace(base_mode=1, custom_mode=4))},
        )
        self.commands = []
        self.diagnostics = Diagnostics(
            self.reader, mav.MAVLink(None, 255, 190), write=self.write, brake_rc_readback=True,
        )

    def write(self, fd, packet):
        self.commands.extend(mav.MAVLink(None).parse_buffer(packet))
        return len(packet)

    def interval(self, interval):
        message = mav.MAVLink_message_interval_message(65, interval)
        message.pack(mav.MAVLink(None, 1, 1))
        self.diagnostics.observe(message)

    def ack(self, result):
        message = mav.MAVLink_command_ack_message(511, result, target_system=255, target_component=190)
        message.pack(mav.MAVLink(None, 1, 1))
        self.diagnostics.observe(message)

    def test_repairs_interval_and_checks_again_after_reconnect(self):
        self.diagnostics.tick(None)
        self.assertEqual(self.commands[-1].command, 510)
        self.interval(1000000)
        self.diagnostics.tick(None)
        self.assertEqual(self.commands[-1].command, 511)
        self.assertEqual(self.commands[-1].param2, 100000)
        self.ack(mav.MAV_RESULT_ACCEPTED)
        self.diagnostics.tick(None)
        self.assertEqual(self.commands[-1].command, 510)
        self.assertIsNone(self.diagnostics.service_rc())
        self.interval(100000)
        self.diagnostics.rc = {'at': self.now}
        self.assertEqual(self.diagnostics.service_rc(), {'at': self.now})
        self.reader.heartbeat_safety_serial += 1
        self.assertIsNone(self.diagnostics.service_rc())
        self.diagnostics.tick(None)
        self.assertEqual([packet.command for packet in self.commands], [510, 511, 510, 510])
        self.interval(100000)
        self.assertIsNone(self.diagnostics.service_rc())  # Old evidence was cleared.

    def test_rejected_set_keeps_service_rc_unavailable(self):
        self.diagnostics.tick(None)
        self.interval(1000000)
        self.diagnostics.tick(None)
        self.ack(mav.MAV_RESULT_DENIED)
        self.diagnostics.tick(None)
        self.assertEqual(self.diagnostics.brake_rc_state, 'REJECTED')
        self.assertIsNone(self.diagnostics.service_rc())
        self.assertEqual(len(self.commands), 2)


if __name__ == '__main__':
    unittest.main()
