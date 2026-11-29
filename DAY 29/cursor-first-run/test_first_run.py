"""Offline checks for the first controlled run Owner patch. No serial, no network, no hardware.

PYTHONPATH must contain the staged payload: <stage>/owner, <stage>/optical, <stage>.
"""
import os
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

from pymavlink.dialects.v20 import ardupilotmega as mav

from stop_latch_test import diagnostics as diag_mod
from stop_latch_test import externalnav
from stop_latch_test.diagnostics import Diagnostics, LOCAL_BENCH_ORIGIN_RAW

if not hasattr(os, 'O_NOFOLLOW'):  # Windows test host only.
    os.O_NOFOLLOW = 0

OLD_HOME = (449999996, 149999991, 2500)
FC = mav.MAVLink(None, srcSystem=1, srcComponent=1)


def from_fc(message):
    """Round-trip through the wire so source headers are real."""
    parser = mav.MAVLink(None)
    return parser.parse_buffer(message.pack(FC))[0]


def decode(packet):
    return mav.MAVLink(None).parse_buffer(packet)[0]


class Reader:
    def __init__(self):
        self.now = 100.0
        self.lock = threading.RLock()
        self.heartbeat_safety_serial = 1
        self.state, self.source, self.timeout = 'READING', (1, 1), 1.5
        self.messages = {}
        self.heartbeat(armed=False)

    def clock(self):
        return self.now

    def heartbeat(self, armed=False):
        hb = from_fc(mav.MAVLink_heartbeat_message(10, 3, 1 | (128 if armed else 0), 4, 4, 3))
        self.messages['HEARTBEAT'] = (self.now, hb)


class Base(unittest.TestCase):
    def make(self, **kwargs):
        self.reader = Reader()
        self.sent = []
        encoder = mav.MAVLink(None, srcSystem=255, srcComponent=190)

        def write(fd, packet):
            self.sent.append(decode(packet))
            return len(packet)

        kwargs.setdefault('navigation_readback', True)
        self.diag = Diagnostics(self.reader, encoder, write=write, **kwargs)
        self.diag.queue.clear()  # Isolate from the periodic parameter readback.
        return self.diag

    def step(self, dt=0.05):
        self.reader.now += dt
        self.reader.heartbeat()

    def tick(self):
        self.step()
        self.diag.tick(3)

    def observe(self, message):
        self.step(0.01)
        self.diag.observe(from_fc(message))

    def commands(self):
        return [(m.get_type(), getattr(m, 'command', None), getattr(m, 'param1', None)) for m in self.sent]


def origin_msg(raw=LOCAL_BENCH_ORIGIN_RAW):
    return mav.MAVLink_gps_global_origin_message(*raw, 0)


def home_msg(raw):
    return mav.MAVLink_home_position_message(*raw, 0, 0, 0, [1, 0, 0, 0], 0, 0, 0, 0)


def ack(command, result=mav.MAV_RESULT_ACCEPTED):
    return mav.MAVLink_command_ack_message(command, result, 0, 0, 255, 190)


class HomeReplacement(Base):
    def start(self, guard=lambda now: True, claim=lambda: None):
        self.make()
        self.claims = []

        def counted_claim():
            self.claims.append(1)
            claim()

        self.diag.configure_local_ekf('home', guard, counted_claim)
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, 'PROBING_ORIGIN')
        self.observe(origin_msg())
        self.assertEqual(self.diag.local_ekf_state, 'HOME_ORIGIN_CONFIRMED')
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, 'PROBING_HOME')

    def set_home_sent(self):
        return [m for m in self.sent if m.get_type() == 'COMMAND_INT' and m.command == mav.MAV_CMD_DO_SET_HOME]

    def to_ack(self, existing=OLD_HOME):
        self.start()
        if existing is not None:
            self.observe(home_msg(existing))
        self.reader.now += 3.1
        self.tick()

    def test_replaces_existing_different_home_with_independent_readback(self):
        self.to_ack()
        [cmd] = self.set_home_sent()
        self.assertEqual((cmd.frame, cmd.param1, cmd.x, cmd.y, cmd.z),
                         (mav.MAV_FRAME_GLOBAL, 0, 450000000, 150000000, 0))
        self.observe(ack(mav.MAV_CMD_DO_SET_HOME))
        self.assertEqual(self.diag.local_ekf_state, 'HOME_REQUEST_READBACK')
        self.tick()
        self.assertEqual(self.sent[-1].param1, mav.MAVLINK_MSG_ID_HOME_POSITION)
        self.observe(home_msg(LOCAL_BENCH_ORIGIN_RAW))
        self.assertEqual(self.diag.local_ekf_state, 'HOME_ORIGIN_REREAD')
        self.tick()
        self.assertEqual(self.sent[-1].param1, mav.MAVLINK_MSG_ID_GPS_GLOBAL_ORIGIN)
        self.observe(origin_msg())
        self.assertEqual(self.diag.local_ekf_state, 'HOME_CONFIRMED')
        count = len(self.sent)
        for _ in range(5):
            self.tick()
        self.assertEqual(len(self.sent), count)
        self.assertEqual(self.claims, [1])
        snap = self.diag.snapshot()
        self.assertEqual(snap['local_ekf_home_before_raw'], list(OLD_HOME))
        self.assertEqual(snap['local_ekf_setup'], 'HOME_CONFIRMED')
        self.assertFalse(any(m.get_type() == 'SET_GPS_GLOBAL_ORIGIN' for m in self.sent))

    def test_absent_home_is_set_and_read_back(self):
        self.to_ack(existing=None)
        self.assertEqual(len(self.set_home_sent()), 1)
        self.assertIsNone(self.diag.snapshot()['local_ekf_home_before_raw'])

    def test_matching_home_is_not_rewritten_but_read_back(self):
        self.to_ack(existing=LOCAL_BENCH_ORIGIN_RAW)
        self.assertEqual(self.set_home_sent(), [])
        self.assertEqual(self.diag.local_ekf_state, 'HOME_REQUEST_READBACK')
        self.tick()
        self.observe(home_msg(LOCAL_BENCH_ORIGIN_RAW))
        self.tick()
        self.observe(origin_msg())
        self.assertEqual(self.diag.local_ekf_state, 'HOME_CONFIRMED')

    def test_rejected_ack_blocks(self):
        self.to_ack()
        self.observe(ack(mav.MAV_CMD_DO_SET_HOME, mav.MAV_RESULT_DENIED))
        self.assertEqual(self.diag.local_ekf_state, f'BLOCKED_HOME_ACK_{mav.MAV_RESULT_DENIED}')
        count = len(self.sent)
        self.tick()
        self.assertEqual(len(self.sent), count)

    def test_ack_for_other_sender_ignored_then_timeout(self):
        self.to_ack()
        self.observe(mav.MAVLink_command_ack_message(mav.MAV_CMD_DO_SET_HOME, 0, 0, 0, 255, 1))
        self.assertEqual(self.diag.local_ekf_state, 'WAIT_HOME_ACK')
        self.reader.now += 3.1
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_EKF_CONFIRMATION_TIMEOUT')

    def test_home_readback_mismatch_blocks(self):
        self.to_ack()
        self.observe(ack(mav.MAV_CMD_DO_SET_HOME))
        self.tick()
        self.observe(home_msg(OLD_HOME))
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_HOME_MISMATCH')

    def test_origin_changed_after_home_blocks(self):
        self.to_ack()
        self.observe(ack(mav.MAV_CMD_DO_SET_HOME))
        self.tick()
        self.observe(home_msg(LOCAL_BENCH_ORIGIN_RAW))
        self.tick()
        self.observe(origin_msg((450000001, 150000000, 0)))
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_ORIGIN_CHANGED')

    def test_origin_mismatch_never_sends_home(self):
        self.make()
        self.diag.configure_local_ekf('home', lambda now: True, lambda: None)
        self.tick()
        self.observe(origin_msg((450000001, 150000000, 0)))
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_ORIGIN_MISMATCH')
        self.tick()
        self.assertFalse(any(getattr(m, 'command', None) == mav.MAV_CMD_DO_SET_HOME for m in self.sent))

    def test_missing_origin_never_sets_origin_or_home(self):
        self.make()
        self.diag.configure_local_ekf('home', lambda now: True, lambda: None)
        self.tick()
        self.reader.now += 3.1
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_ID49_REQUIRED')
        self.assertEqual([m.get_type() for m in self.sent], ['COMMAND_LONG'])

    def test_guard_loss_before_write_blocks(self):
        safe = [True]
        self.start(guard=lambda now: safe[0])
        self.observe(home_msg(OLD_HOME))
        safe[0] = False
        self.reader.now += 3.1
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_EKF_SAFETY_CHANGED')
        self.assertEqual(self.set_home_sent(), [])

    def test_unsafe_owner_never_claims(self):
        self.make()
        claims = []
        self.diag.configure_local_ekf('home', lambda now: False, lambda: claims.append(1))
        for _ in range(3):
            self.tick()
        self.assertEqual((claims, self.sent, self.diag.local_ekf_state), ([], [], 'WAIT_SAFE_OWNER'))

    def test_used_claim_blocks_without_writes(self):
        self.make()

        def used():
            raise FileExistsError

        self.diag.configure_local_ekf('home', lambda now: True, used)
        self.tick()
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_EKF_APPROVAL_ALREADY_USED_OR_UNAVAILABLE')
        self.assertEqual(self.sent, [])

    def test_owner_epoch_change_blocks(self):
        self.to_ack()
        self.reader.heartbeat_safety_serial += 1
        self.observe(ack(mav.MAV_CMD_DO_SET_HOME))
        self.assertEqual(self.diag.local_ekf_state, 'BLOCKED_OWNER_EPOCH_CHANGED')

    def test_origin_and_src2_actions_unchanged(self):
        self.make()
        self.diag.configure_local_ekf('src2', lambda now: True, lambda: None)
        self.tick()
        self.observe(origin_msg())
        self.assertEqual(self.diag.local_ekf_state, 'SRC2_ORIGIN_CONFIRMED')
        self.make()
        self.diag.configure_local_ekf('origin', lambda now: True, lambda: None)
        self.tick()
        self.reader.now += 3.1
        self.tick()
        self.assertEqual(self.sent[-1].get_type(), 'SET_GPS_GLOBAL_ORIGIN')


class LocalPositionInterval(Base):
    def interval_requests(self):
        return [m for m in self.sent if getattr(m, 'command', None) == mav.MAV_CMD_SET_MESSAGE_INTERVAL]

    def test_single_request_and_ack(self):
        self.make(local_position_interval=100000)
        self.tick()
        [req] = self.interval_requests()
        self.assertEqual((req.target_system, req.param1, req.param2), (1, 32, 100000))
        self.observe(ack(mav.MAV_CMD_SET_MESSAGE_INTERVAL))
        self.assertEqual(self.diag.lpn_request_state, 'ACK_ACCEPTED')
        for _ in range(5):
            self.tick()
        self.assertEqual(len(self.interval_requests()), 1)

    def test_restore_default_rate(self):
        self.make(local_position_interval=0)
        self.tick()
        self.assertEqual(self.interval_requests()[0].param2, 0)

    def test_not_sent_while_armed_or_command_pending(self):
        self.make(local_position_interval=100000)
        self.reader.heartbeat(armed=True)
        self.diag.tick(3)
        self.reader.heartbeat()
        self.diag.tick(3, command_pending=True)
        self.assertEqual(self.interval_requests(), [])

    def test_ack_timeout_no_retry(self):
        self.make(local_position_interval=100000)
        self.tick()
        self.reader.now += 3.1
        for _ in range(3):
            self.tick()
        self.assertEqual(self.diag.lpn_request_state, 'ACK_TIMEOUT')
        self.assertEqual(len(self.interval_requests()), 1)

    def test_rejected_ack(self):
        self.make(local_position_interval=100000)
        self.tick()
        self.observe(ack(mav.MAV_CMD_SET_MESSAGE_INTERVAL, mav.MAV_RESULT_UNSUPPORTED))
        self.assertEqual(self.diag.lpn_request_state, 'ACK_REJECTED')

    def test_rate_from_autopilot_timestamps(self):
        self.make(local_position_interval=100000)
        for i in range(21):
            self.observe(mav.MAVLink_local_position_ned_message(1000 + 100 * i, 0, 0, 0, 0, 0, 0))
        rate = self.diag.snapshot()['local_position_rate']
        self.assertAlmostEqual(rate['autopilot_rate_hz'], 10.0)
        self.assertTrue(rate['fresh'])
        self.observe(mav.MAVLink_local_position_ned_message(50, 0, 0, 0, 0, 0, 0))
        self.assertEqual(self.diag.snapshot()['local_position_rate']['samples'], 1)
        self.reader.now += 2
        self.assertIsNone(self.diag.snapshot()['local_position_rate']['autopilot_rate_hz'])

    def test_waits_for_local_ekf_action(self):
        self.make(local_position_interval=100000)
        self.diag.configure_local_ekf('home', lambda now: True, lambda: None)
        self.tick()
        self.assertEqual(self.interval_requests(), [])
        self.observe(origin_msg((1, 1, 0)))
        self.tick()
        self.assertEqual(len(self.interval_requests()), 1)

    def test_constructor_rejects_unsupported(self):
        with self.assertRaises(ValueError):
            self.make(local_position_interval=50000)
        with self.assertRaises(ValueError):
            self.make(local_position_interval=100000, navigation_readback=False)

    def test_disabled_by_default(self):
        self.make()
        self.tick()
        self.assertEqual(self.interval_requests(), [])
        self.assertNotIn('local_position_rate', self.diag.snapshot())


def import_hold_runner():
    stubs = {
        'werkzeug': None, 'werkzeug.serving': dict(make_server=None),
        'web_hmi.app': dict(create_app=None), 'web_hmi.pixhawk_telemetry': dict(PixhawkTelemetry=None),
        'web_hmi.pixhawk_owner_client': dict(open_with_owner_helper=None),
        'stop_latch_test.hold_bench': dict(HoldBench=None, hold_sender=None),
        'stop_latch_test.stop_latch': dict(monitor=None), 'stop_latch_test.server': dict(create_app=None),
    }
    for name, attrs in stubs.items():
        if name not in sys.modules or attrs is not None:
            module = types.ModuleType(name)
            for key, value in (attrs or {}).items():
                setattr(module, key, value)
            sys.modules.setdefault(name, module)
    if not hasattr(os, 'getuid'):
        os.getuid = lambda: 1000
    from stop_latch_test import hold_runner
    return hold_runner


OWNER = ['--journal', 'j', '--externalnav-observe-only', '--web-disarm-socket', '/run/s', '--web-disarm-db', 'd',
         '--web-disarm-client-uid', '4242', '--web-disarm-client-gid', '4243']
HOLD_ONLY = OWNER + ['--functional-brake-boot-id', 'b', '--brake-hold-only', '--observe-brake-pwm',
                     '--navigation-readback']
B2_LOG = HOLD_ONLY + ['--stage3-operator-mode', 'B2', '--stage3-bench-approval-file', 'a',
                      '--stage3-lua-attestation-file', 'l', '--stage3-log-approval-file', 'g',
                      '--stage3-log-journal-directory', 'jd']


class Parser(unittest.TestCase):
    def setUp(self):
        self.hr = import_hold_runner()

    def rejects(self, argv):
        with mock.patch('sys.stderr'), self.assertRaises(SystemExit):
            self.hr.parse_args(argv)

    def test_home_action_profile(self):
        args = self.hr.parse_args(HOLD_ONLY + ['--local-ekf-bench-action', 'home',
                                               '--local-position-interval-us', '100000'])
        self.assertEqual((args.local_ekf_bench_action, args.local_position_interval_us), ('home', 100000))

    def test_home_action_still_excludes_missions_and_tx(self):
        self.rejects(HOLD_ONLY + ['--local-ekf-bench-action', 'home', '--dynamic-mission-profile', 'p'])
        self.rejects(HOLD_ONLY + ['--local-ekf-bench-action', 'home', '--nav-bench-tx'])
        self.rejects(OWNER + ['--local-ekf-bench-action', 'home'])

    def test_interval_requires_hold_only_navigation_owner(self):
        self.rejects(OWNER + ['--local-position-interval-us', '100000'])
        self.rejects(HOLD_ONLY + ['--local-position-interval-us', '50000'])

    def test_operator_profiles_stay_write_free(self):
        self.hr.parse_args(B2_LOG)
        self.rejects(B2_LOG + ['--local-position-interval-us', '100000'])
        self.rejects(B2_LOG + ['--local-position-interval-us', '0'])

    def test_admission_requires_mission_profile_and_fixed_marker(self):
        args = self.hr.parse_args(HOLD_ONLY + ['--dynamic-mission-profile', 'p', '--nav-mission-tx',
                                               '--mission-admission-marker', '/run/ugv-first-run/admission'])
        self.assertEqual(args.mission_admission_marker, '/run/ugv-first-run/admission')
        self.rejects(HOLD_ONLY + ['--mission-admission-marker', '/run/ugv-first-run/admission'])
        self.rejects(HOLD_ONLY + ['--dynamic-mission-profile', 'p', '--mission-admission-marker', '/tmp/x'])

    def test_ekf_xy_still_excludes_missions(self):
        self.rejects(B2_LOG + ['--ekf-xy-marker', '/run/ugv-stage3-ekf-xy/authorization',
                               '--dynamic-mission-profile', 'p'])


class Blocked(ValueError):
    pass


class FakeMission:
    def __init__(self, error=None):
        self.state, self.execution_admitted, self.error = 'VERIFIED', False, error
        self.transfer = types.SimpleNamespace(request_id='0123abcd-0000-4000-8000-00000000abcd')
        self.calls = 0

    def admit_execution(self):
        self.calls += 1
        if self.error:
            raise Blocked(self.error)
        self.execution_admitted = True


class Admission(unittest.TestCase):
    def setUp(self):
        self.hr = import_hold_runner()
        self.dir = tempfile.TemporaryDirectory()
        self.marker = {}
        patches = [mock.patch.object(self.hr, 'root_directory', lambda path: True),
                   mock.patch.object(self.hr, 'root_attested',
                                     lambda path, expected: self.marker.get(path) == expected)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.dir.cleanup()

    def build(self, mission):
        return self.hr.mission_admission(mission, '/run/ugv-first-run/admission', 'boot-1', self.dir.name, Blocked)

    def grant(self, mission, boot='boot-1'):
        self.marker['/run/ugv-first-run/admission'] = f'FIRST-RUN {boot} {mission.transfer.request_id}'

    def test_no_marker_no_admission(self):
        mission = FakeMission()
        status, tick = self.build(mission)
        tick()
        self.assertEqual((status['state'], mission.calls, os.listdir(self.dir.name)), ('CLOSED', 0, []))

    def test_marker_for_other_boot_or_mission_ignored(self):
        mission = FakeMission()
        status, tick = self.build(mission)
        self.grant(mission, boot='old-boot')
        tick()
        self.marker['/run/ugv-first-run/admission'] = 'FIRST-RUN boot-1 ffffffff-0000-4000-8000-000000000000'
        tick()
        self.assertEqual((status['state'], mission.calls), ('CLOSED', 0))

    def test_one_shot_admission(self):
        mission = FakeMission()
        status, tick = self.build(mission)
        self.grant(mission)
        tick()
        tick()
        self.assertEqual((status['state'], mission.calls), ('ADMITTED', 1))
        self.assertEqual(os.listdir(self.dir.name), [f'mission-admission-{mission.transfer.request_id}'])

    def test_refusal_is_final(self):
        mission = FakeMission(error='Виконання місії не погоджене для цього профілю')
        status, tick = self.build(mission)
        self.grant(mission)
        tick()
        mission.error = None
        tick()
        self.assertEqual((status['state'], mission.calls), ('REFUSED', 1))
        self.assertIn('не погоджене', status['reason'])

    def test_used_claim_refuses_without_call(self):
        mission = FakeMission()
        Path(self.dir.name, f'mission-admission-{mission.transfer.request_id}').touch()
        status, tick = self.build(mission)
        self.grant(mission)
        tick()
        self.assertEqual((status['state'], mission.calls), ('REFUSED', 0))

    def test_only_verified_mission(self):
        mission = FakeMission()
        mission.state = 'UPLOADED'
        status, tick = self.build(mission)
        self.grant(mission)
        tick()
        self.assertEqual((status['state'], mission.calls), ('CLOSED', 0))

    def test_real_mission_owner_gates_are_not_bypassed(self):
        from navigation.dynamic_mission import Blocked as MissionBlocked
        from navigation.mission_owner import MissionOwner
        reader = Reader()
        nav = types.SimpleNamespace(snapshot=lambda: dict(tx_enabled=False, pose_fresh=False, tx_fresh=False, sent=0),
                                    alignment_check=lambda: True, route_pose=lambda: None, tx=False)
        diagnostics = types.SimpleNamespace(origin=None, home=None, readback_epoch=1)
        owner = MissionOwner(reader, nav, diagnostics, mav.MAVLink(None, srcSystem=255, srcComponent=190),
                             {}, {'markers': []}, self.dir.name, lambda: True, lambda fd, target: None,
                             surveyed_map=True, require_live_tx=True,
                             traction_readiness=lambda: dict(ready=False, reason='BRAKE_HOLD_ONLY'))
        owner.state, owner.session.state = 'VERIFIED', 'REQUESTED'
        owner.transfer.request_id = '0123abcd-0000-4000-8000-00000000abcd'
        status, tick = self.hr.mission_admission(owner, '/run/ugv-first-run/admission', 'boot-1',
                                                 self.dir.name, MissionBlocked)
        self.marker['/run/ugv-first-run/admission'] = f'FIRST-RUN boot-1 {owner.transfer.request_id}'
        tick()
        self.assertEqual(status['state'], 'REFUSED')
        self.assertFalse(owner.execution_admitted)
        self.assertEqual(owner.session.state, 'REQUESTED')


class AlignmentStatus(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.record = self.dir / 'alignment-verified.json'
        optical = Path(externalnav.__file__).resolve().parents[2] / 'optical'
        import hashlib
        self.hashes = {name: hashlib.sha256((optical / name).read_bytes()).hexdigest()
                       for name in ('camera_calibration_fisheye.npz', 'rover_config.json',
                                    'marker_map.json', 'pose_transform_2d.py')}
        real_lstat, real_read = Path.lstat, Path.read_text

        def lstat(path, *a, **k):
            info = real_lstat(path, *a, **k)
            if Path(path) in (self.dir, self.record):
                return os.stat_result((0o100644 if Path(path) == self.record else 0o40755,) + tuple(info)[1:4]
                                      + (0,) + tuple(info)[5:])
            return info

        def read_text(path, *a, **k):
            if Path(path).as_posix() == '/proc/sys/kernel/random/boot_id':
                return 'boot-1\n'
            return real_read(path, *a, **k)

        for p in (mock.patch.object(Path, 'lstat', lstat), mock.patch.object(Path, 'read_text', read_text),
                  mock.patch.object(externalnav, 'ALIGNMENT_PATH', self.record)):
            p.start()
            self.addCleanup(p.stop)

    def write(self, **changes):
        import json
        record = dict(boot_id='boot-1', camera_mount_verified=True, mapped_markers_verified=True,
                      sha256=dict(self.hashes))
        record.update(changes)
        self.record.write_text(json.dumps(record))
        return record

    def check(self, reason):
        record, got = externalnav.alignment_status()
        self.assertEqual(got, reason)
        self.assertEqual(bool(externalnav.alignment_record()), reason == 'VERIFIED')
        return record

    def test_reasons(self):
        self.check('RECORD_MISSING_OR_UNREADABLE')
        self.record.write_text('{')
        self.check('RECORD_INVALID')
        self.write(camera_mount_verified=False)
        self.check('RECORD_FACTS_NOT_VERIFIED')
        self.write(boot_id='old-boot')
        self.check('RECORD_BOOT_MISMATCH')
        self.write(sha256=dict(self.hashes, **{'marker_map.json': '0' * 64}))
        self.check('ASSET_HASH_MISMATCH_marker_map.json')
        record = self.write()
        self.assertEqual(self.check('VERIFIED'), record)

    def test_mission_grant_adds_transform_hash(self):
        hashes = dict(self.hashes)
        del hashes['pose_transform_2d.py']
        self.write(sha256=hashes, nav_mission={})
        self.check('ASSET_HASH_MISMATCH_pose_transform_2d.py')

    def test_template_matches_checked_fields(self):
        import json
        template = json.loads((Path(__file__).parent / 'alignment-verified.first-run.template.json')
                              .read_text(encoding='utf-8'))
        for key in ('boot_id', 'camera_mount_verified', 'mapped_markers_verified', 'sha256', 'nav_mission'):
            self.assertIn(key, template)
        self.assertEqual(set(template['sha256']), set(self.hashes))
        self.assertEqual(template['sha256']['marker_map.json'], self.hashes['marker_map.json'])


if __name__ == '__main__':
    unittest.main()
