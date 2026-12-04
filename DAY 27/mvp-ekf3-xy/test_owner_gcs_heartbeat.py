import contextlib
import io
import unittest

from pymavlink.dialects.v20 import ardupilotmega as mav
from stop_latch_test.hold_runner import build_owner_heartbeat, parse_args


class OwnerHeartbeatTest(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.frames = []
        self.encoder = mav.MAVLink(None, srcSystem=255, srcComponent=190)
        self.message = mav.MAVLink_heartbeat_message(
            mav.MAV_TYPE_GCS, mav.MAV_AUTOPILOT_INVALID, 0, 0, mav.MAV_STATE_ACTIVE, 3
        )
        self.tick = build_owner_heartbeat(lambda: self.now, self.encoder, self.message, self.write)

    def write(self, fd, packet):
        self.frames.append((fd, packet))
        return len(packet)

    def test_single_descriptor_rate_and_no_catchup_after_stalled_tick(self):
        for self.now in (0, 0.1, 0.499, 0.5, 0.75, 1, 10):
            self.tick(8, True)
        self.assertEqual(len(self.frames), 4)
        decoder = mav.MAVLink(None)
        for seq, (fd, packet) in enumerate(self.frames):
            msg = decoder.decode(bytearray(packet))
            self.assertEqual((fd, msg.get_msgId(), msg.get_srcSystem(), msg.get_srcComponent(),
                              msg.get_seq()), (8, 0, 255, 190, seq))

    def test_guard_and_partial_write(self):
        self.tick(8, False)
        self.assertEqual(self.frames, [])
        short_write = build_owner_heartbeat(lambda: self.now, self.encoder, self.message,
                                            lambda fd, packet: len(packet) - 1)
        with self.assertRaises(OSError):
            short_write(8, True)
        self.assertEqual(self.encoder.seq, 0)

    def test_opt_in_rejects_outside_approved_profile(self):
        self.assertFalse(parse_args(['--journal', 'private']).gcs_heartbeat_bench)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            parse_args(['--journal', 'private', '--gcs-heartbeat-bench'])


if __name__ == '__main__':
    unittest.main()
