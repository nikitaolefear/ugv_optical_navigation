"""Combined overlay checks using the patched parser and real B2/ExternalNav helpers."""
import contextlib
import io
import os
from pathlib import Path
import shlex
from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock, patch

from disarm_control.ekf_xy import StaticXYWindow
from disarm_control.stage3_observers import ClockProbe, SourceObserver
from disarm_control.stage3_operator import BenchOperator
from pymavlink.dialects.v20 import ardupilotmega as mav
from stop_latch_test.externalnav import static_planar_message
from stop_latch_test import hold_runner
from stop_latch_test.hold_runner import parse_args
from disarm_control.stage3 import Refused
from review import assess


class CombinedTest(unittest.TestCase):
    def setUp(self):
        self.now = 20.
        self.probe = ClockProbe(mono_ns=lambda: round(self.now * 1e9),
                                time_ns=lambda: round((self.now + 99) * 1e9))
        self.operator = BenchOperator('B2', lambda: self.now, lambda: True, dict, pi_boot='synthetic')
        self.operator.probe = self.probe
        self.operator.source = SourceObserver(self.probe, provenance=lambda: True)
        self.marker = False
        self.safe = self.idle = self.log = self.pose = True
        self.out = []
        self.encoder = mav.MAVLink(None, srcSystem=255, srcComponent=190)
        self.fc = mav.MAVLink(None, srcSystem=1, srcComponent=1)

        def send(_fd, frame):
            self.out.append(frame.pack(self.encoder))

        def packet(now):
            if not self.pose:
                return None
            grant = dict(vesc_physically_isolated=True, expires_monotonic=100.,
                         ekf_origin_wgs84_msl=[45, 15, 0], datum_to_ekf_ned=[0, 0, 0])
            record = dict(nav_bench=grant, sha256={'marker_map.json':
                'b1a0707d53614c83869e4adffd5ab0d82a9a593969cc1fd606c4b0fabe49039d'})
            params = dict(AHRS_EKF_TYPE=3, EK3_ENABLE=1, EK3_SRC_OPTIONS=0,
                          EK3_SRC2_POSXY=6, EK3_SRC2_YAW=6, EK3_SRC2_POSZ=1,
                          VISO_TYPE=1, VISO_QUAL_MIN=0, VISO_POS_X=0, VISO_POS_Y=0, VISO_POS_Z=0)
            for source in (1, 2, 3):
                for field in ('POSZ', 'VELZ', 'VELXY'):
                    params.setdefault(f'EK3_SRC{source}_{field}', 0)
            origin = dict(latitude_deg=45, longitude_deg=15, altitude_msl_m=0)
            pose = dict(x=.1, y=.2, q=(1, 0, 0, 0), acquired_at=now - .01)
            return static_planar_message(pose, now, origin, {k: dict(value=v) for k, v in params.items()}, record)

        self.window = StaticXYWindow(lambda: self.now, self.probe, self.operator.source,
                                     lambda _: self.marker, lambda: self.safe, lambda: self.idle,
                                     lambda: self.log, packet, send)
        self.refresh_clock()
        self.observe(mav.MAVLink_statustext_message(6, b'S3SRC1 1 20000'))

    def observe(self, message):
        message.pack(self.fc)
        self.operator.observe(message)
        self.window.observe(message)

    def refresh_clock(self):
        self.probe.poll(lambda _: None)
        nonce = self.probe.pending[0]
        self.observe(mav.MAVLink_timesync_message(round(self.now*1e9), nonce))

    def tick(self):
        self.window.tick(0, lambda _: None)

    def profile_args(self):
        fixture = Path(__file__).resolve().parent.parent / 'b2-parser-fixture.conf'
        command = shlex.split(fixture.read_text().splitlines()[-1])[4:]
        command[command.index('--web-disarm-client-uid')+1] = str(os.getuid()+1)
        command[command.index('--web-disarm-client-gid')+1] = '123'
        command += ['--stage3-lua-attestation-file', '/synthetic/lua',
                    '--stage3-log-approval-file', '/synthetic/log', '--stage3-log-journal-directory',
                    '/synthetic/db', '--ekf-xy-marker', '/run/ugv-stage3-ekf-xy/authorization']
        return command

    def test_default_closed_and_combined_parser_excludes_other_writers(self):
        command = self.profile_args()
        self.assertTrue(parse_args(command).externalnav_observe_only)
        with contextlib.redirect_stderr(io.StringIO()):
            for extra in (['--dynamic-mission-profile', 'x'], ['--nav-bench-tx'],
                          ['--nav-mission-tx'], ['--enable-bench-hold']):
                with self.subTest(extra=extra), self.assertRaises(SystemExit):
                    parse_args(command + extra)
        self.tick()
        self.assertEqual(self.out, [])

    def test_real_owner_wires_exclusion_and_closes_on_disconnect(self):
        args = parse_args(self.profile_args())
        args.functional_brake_boot_id = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        reader = Mock(clock=lambda: self.now, state='READING', source=(1, 1),
                      heartbeat_safety_serial=1)
        nav = Mock()
        production = Mock()
        transport = Mock()
        captured = {}

        def window_factory(*inputs):
            window = StaticXYWindow(*inputs)
            captured['window'] = window
            return window

        def owner_server(*_args, **options):
            captured['options'] = options
            return Mock()

        with contextlib.ExitStack() as stack:
            replacements = {
                'stop_latch_test.hold_runner.parse_args': lambda: args,
                'stop_latch_test.hold_runner.PixhawkTelemetry': Mock(return_value=reader),
                'stop_latch_test.hold_runner.HoldBench': Mock(),
                'stop_latch_test.hold_runner.os.path.isfile': Mock(return_value=True),
                'stop_latch_test.hold_runner.threading.Thread': Mock(),
                'stop_latch_test.hold_runner.make_server': Mock(),
                'stop_latch_test.hold_runner.telemetry_app': Mock(),
                'stop_latch_test.hold_runner.atexit.register': Mock(),
                'stop_latch_test.diagnostics.Diagnostics': Mock(),
                'stop_latch_test.externalnav.ExternalNav': Mock(return_value=nav),
                'disarm_control.engine.DisarmEngine': Mock(),
                'disarm_control.ipc.OwnerServer': owner_server,
                'disarm_control.log_queue.LogQueue': Mock(return_value=transport),
                'disarm_control.ekf_xy.StaticXYWindow': window_factory,
                'production_stop.owner_bridge.OwnerProductionStop': Mock(return_value=production),
                'production_stop.brake_link.BrakeLink': Mock(),
            }
            for name, replacement in replacements.items():
                stack.enter_context(patch(name, replacement))
            hold_runner.main()
            options = captured['options']
            self.assertIsNone(options['mission_operations'])
            self.assertIsNone(options['arm_operations'])
            window = captured['window']
            self.assertEqual(window.state, 'CLOSED')
            window.state = 'ACTIVE'
            for operation in ('S3_BENCH_REQUEST', 'S3_LOG_RESTORE'):
                with self.subTest(operation=operation), self.assertRaises(Refused):
                    options['stage3_dispatch'](None, operation, {})
            reader.owner_lost()
            self.assertEqual(window.reason, 'OWNER_LOST')

    def test_deadline_does_not_resume(self):
        self.marker = True
        self.tick()
        self.now += 8
        self.refresh_clock()
        self.observe(mav.MAVLink_statustext_message(6, b'S3SRC1 1 28000'))
        self.tick()
        self.assertEqual(self.window.reason, 'DEADLINE')
        self.tick()
        self.assertEqual(len(self.out), 1)

    def test_one_window_loses_pose_and_holds_diagnostic_tail(self):
        self.marker = True
        self.tick()
        self.assertEqual(self.window.state, 'ACTIVE')
        self.assertEqual(mav.MAVLink(None).parse_char(self.out[0]).get_type(), 'VISION_POSITION_ESTIMATE')
        self.pose = False
        self.tick()
        self.assertEqual(self.window.reason, 'POSE_OR_ALIGNMENT_LOST')
        self.assertTrue(self.window.hold_transport())
        self.pose = True
        self.now += 1
        self.tick()
        self.assertFalse(self.window.hold_transport())
        self.assertEqual(len(self.out), 1)

    def test_unready_log_or_busy_transport_refuses_admission(self):
        self.marker = True
        self.log = False
        self.idle = False
        self.tick()
        self.assertEqual(self.window.reason, 'ADMISSION_REFUSED')
        self.assertEqual(self.out, [])

    def test_revoke_after_build_prevents_write(self):
        build = self.window.build

        def lose_guard(now):
            packet = build(now)
            self.marker = False
            return packet

        self.marker = True
        self.window.build = lose_guard
        self.tick()
        self.assertEqual(self.window.state, 'TERMINAL')
        self.assertEqual(self.out, [])

    def test_stale_timesync_and_partial_write_are_terminal(self):
        self.marker = True

        def partial(_fd, _frame):
            raise OSError('short write')

        self.window.send = partial
        self.tick()
        self.assertEqual(self.window.reason, 'WRITE_FAULT')
        self.now += 10
        self.assertTrue(self.window.hold_transport())
        self.assertEqual(self.window.sent, [])

    def test_timesync_expiry_stops_window(self):
        self.marker = True
        self.tick()
        self.now += 3.01
        self.tick()
        self.assertEqual(self.window.reason, 'GUARD_LOST')
        self.assertEqual(len(self.out), 1)

    def test_evidence_gate_distinguishes_receipt_aiding_and_wrong_src(self):
        anchor = lambda ns: dict(before_ns=ns, after_ns=ns, fc_ns=ns, error_ns=5_000_000)
        status = dict(state='TERMINAL', reason='POSE_OR_ALIGNMENT_LOST', transport_held=False,
                      started=10, stopped=12, anchor_before=anchor(9_000_000_000),
                      anchor_after=anchor(13_000_000_000),
                      sent=[(10_000_000+i, 10.2, 10.21) for i in range(8)],
                      local_samples=[(10.5+i*.2, 10500+i*200, .02, .01, 0, (10.5+i*.2, 16))
                                     for i in range(8)])
        records = [dict(mavpackettype='VISP', TimeUS=10_200_000+i, RTimeUS=10_000_000+i, Ign=0)
                   for i in range(8)]
        records += [dict(mavpackettype='XKFS', TimeUS=10_200_000, C=0, SS=1),
                    dict(mavpackettype='XKF4', TimeUS=10_300_000, PI=0, SS=16)]
        self.assertIn('PRIMARY_CORE_AIDING_NOT_CONFIRMED', assess(status, records, 0, 0, {0}))
        records.append(dict(mavpackettype='MSG', TimeUS=10_400_000,
                            Message='EKF3 IMU0 is using external nav data'))
        self.assertEqual(assess(status, records, 0, 0, {0}), [])
        records[-3]['SS'] = 0
        self.assertIn('SRC2_NOT_CONFIRMED_PER_CORE', assess(status, records, 0, 0, {0}))


if __name__ == '__main__':
    unittest.main()
