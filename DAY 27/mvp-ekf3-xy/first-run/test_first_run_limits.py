import json
from pathlib import Path
import threading
import tempfile
import unittest
from types import SimpleNamespace

from disarm_control.log_disarmed import FAILSAFE_BASELINE, FAILSAFE_TARGET, GUARDS, Refused, execute_failsafe
from disarm_control.log_queue import LogQueue, identity, mav
from navigation.dynamic_mission import (Blocked, MissionSession, OwnerEvidence, Pose,
                                        compile_first_run, compile_leg)
from navigation.marker_catalog import section_covers, validate
from navigation.mission_owner import AUTO, FIRST_RUN_REQUEST, HOLD, MissionOwner
from stop_latch_test.externalnav import ExternalNav
from stop_latch_test.hold_runner import build_owner_heartbeat


class FailsafeWrites(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.safe = dict.fromkeys(GUARDS, True) | {'failsafe_heartbeat': True}
        self.queue = LogQueue(lambda: 1.0, self.tmp.name, 'marker', '1' * 32, 'unused', 10,
                              lambda *args: True, lambda peer: True, lambda: self.safe,
                              lambda: dict(servo5=999, servo6=999, pwm_age=.1, pwm_current=True))
        self.queue.current = identity(dict(hardware='2' * 32, pi_boot='1' * 32,
                                           fc_boot='3' * 32, owner_session='4' * 32))
        self.peer = (10, 20, 30)
        kinds = [mav.MAV_PARAM_TYPE_INT8, mav.MAV_PARAM_TYPE_REAL32, mav.MAV_PARAM_TYPE_INT8]
        self.proof = dict(identity=self.queue.identity(), count=100,
                          failsafe_indices={n: (i, k) for i, (n, k) in enumerate(zip(FAILSAFE_TARGET, kinds))})
        self.queue.discovery = self.proof
        self.values = dict(FAILSAFE_BASELINE)
        self.requests = []
        self.abort = None
        self.queue.exchange = self.exchange

    def exchange(self, message, guard, timeout, accept):
        guard()
        name = message.param_id.decode() if isinstance(message.param_id, bytes) else message.param_id
        self.requests.append((message.get_type(), name))
        if message.get_type() == 'PARAM_SET':
            self.assertIsNone(accept)
            self.assertIn(self.queue.failsafe_journal.load()['phase'], ('enable_intent', 'restore_intent'))
            self.values[name] = message.param_value
            if name == self.abort:
                raise OSError('write outcome uncertain')
            return
        index, kind = self.proof['failsafe_indices'][name]
        self.assertEqual(message.param_index, index)
        reply = mav.MAVLink_param_value_message(name.encode(), self.values[name], kind, 100, index)
        decoder = mav.MAVLink(None)
        reply = decoder.decode(bytearray(reply.pack(mav.MAVLink(None, srcSystem=1, srcComponent=1))))
        self.assertTrue(accept(reply))
        return reply

    def run_action(self, action, payload=None):
        return execute_failsafe(self.queue, self.peer, action, payload or {}, self.proof)

    def test_apply_and_restore_use_only_fixed_parameters_and_separate_reads(self):
        row = self.run_action('failsafe_apply')
        self.assertEqual(row['values'], FAILSAFE_TARGET)
        writes = [name for kind, name in self.requests if kind == 'PARAM_SET']
        self.assertEqual(writes, list(FAILSAFE_TARGET))
        for index, (kind, name) in enumerate(self.requests):
            if kind == 'PARAM_SET':
                self.assertEqual(self.requests[index + 1], ('PARAM_REQUEST_READ', name))
        self.requests.clear()
        self.run_action('failsafe_restore', {'transaction': row['transaction']})
        self.assertEqual(self.values, FAILSAFE_BASELINE)
        self.assertEqual([n for k, n in self.requests if k == 'PARAM_SET'], list(reversed(FAILSAFE_TARGET)))

    def test_unknown_write_outcome_keeps_baseline_and_allows_explicit_recovery(self):
        self.abort = 'FS_GCS_TIMEOUT'
        with self.assertRaises(OSError):
            self.run_action('failsafe_apply')
        pending = self.queue.failsafe_journal.load()
        self.assertEqual(pending['baseline'], FAILSAFE_BASELINE)
        self.assertEqual(pending['phase'], 'enable_intent')
        self.abort = None
        self.safe['failsafe_heartbeat'] = False
        self.run_action('failsafe_restore', {'transaction': pending['transaction']})
        self.assertEqual(self.values, FAILSAFE_BASELINE)

    def test_no_fresh_heartbeat_or_unexpected_baseline_blocks_all_writes(self):
        self.safe['failsafe_heartbeat'] = False
        with self.assertRaises(Refused):
            self.run_action('failsafe_apply')
        self.safe['failsafe_heartbeat'] = True
        self.values['FS_ACTION'] = 1
        with self.assertRaises(Refused):
            self.run_action('failsafe_apply')
        self.assertFalse(any(kind == 'PARAM_SET' for kind, _ in self.requests))


class FirstRunLimits(unittest.TestCase):
    def setUp(self):
        path = Path(__import__('navigation.mission_owner', fromlist=['MissionOwner']).__file__).parent
        cfg = json.loads((path / 'mission-survey/mission-survey.json').read_text())
        origin = cfg['survey']['expected_ekf_origin']
        expected = compile_first_run(cfg, OwnerEvidence(home=origin, origin=origin))
        self.catalog = json.loads((path / 'mission-survey/marker-catalog.json').read_text())
        self.marker_map = json.loads((path.parent / 'optical/marker_map.json').read_text())
        self.owner = MissionOwner.__new__(MissionOwner)
        self.owner.session = SimpleNamespace(config=cfg)
        self.owner.transfer = SimpleNamespace(phase='VERIFIED', expected=expected)
        self.owner.reader = SimpleNamespace(heartbeat_safety_serial=2)
        self.owner.diagnostics = SimpleNamespace(
            readback_epoch=2, local_position=dict(at=1., vn_mps=.06, ve_mps=.06),
            params=dict(WP_SPEED={'value': .1}, WP_RADIUS={'value': .1}))

    def test_two_metre_endpoint_and_old_plan_rejection(self):
        items = self.owner.transfer.expected
        self.assertEqual(FIRST_RUN_REQUEST['distance_m'], 2.0)
        self.assertEqual([(row['command'], row['param1']) for row in items], [(16, 0), (194, 0), (16, 2)])
        self.assertEqual(items[-1]['x'], 450000180)
        self.assertEqual(items[-1]['y'], 150000000)
        cfg = self.owner.session.config
        origin = cfg['survey']['expected_ekf_origin']
        self.owner.transfer.expected = compile_leg(dict(start_m=0, target_m=.5, reverse=False),
                                                   cfg, OwnerEvidence(home=origin, origin=origin))
        self.assertFalse(self.owner._verified_first_run())

    def test_first_run_requires_continuous_coverage_and_facing_forward(self):
        cfg = self.owner.session.config
        origin = cfg['survey']['expected_ekf_origin']
        validate(self.catalog)
        self.assertFalse(section_covers(self.catalog, 0, 2))
        pose = Pose(0, 0, 0, 1., 23)
        session = MissionSession(cfg, self.marker_map, lambda: OwnerEvidence(pose, 1., 1., origin, origin),
                                 clock=lambda: 1.1, catalog=self.catalog,
                                 storage_without_coverage=True, first_run=True)
        with self.assertRaisesRegex(Blocked, 'CONTINUOUS_COVERAGE'):
            session.prepare(FIRST_RUN_REQUEST, create=True)
        self.catalog['confirmed_sections'] = [dict(from_m=0, to_m=1.99, evidence='test')]
        with self.assertRaisesRegex(Blocked, 'CONTINUOUS_COVERAGE'):
            session.prepare(FIRST_RUN_REQUEST, create=True)
        self.catalog['confirmed_sections'][0]['to_m'] = 2
        pose = Pose(0, 0, 180, 1., 23)
        with self.assertRaisesRegex(Blocked, 'FORWARD_SECTION'):
            session.prepare(FIRST_RUN_REQUEST, create=True)
        pose = Pose(0, 0, 0, 1., 23)
        self.assertTrue(session.prepare(FIRST_RUN_REQUEST, create=True)['execution_coverage_confirmed'])
        self.assertEqual(session.items, self.owner.transfer.expected)

    def test_exact_plan_and_fresh_speed_are_required(self):
        self.assertTrue(self.owner._first_run_ready(1.1))
        self.assertFalse(self.owner._first_run_ready(1.26))
        self.owner.diagnostics.local_position['ve_mps'] = .09
        self.assertFalse(self.owner._first_run_ready(1.1))
        self.owner.diagnostics.local_position['ve_mps'] = .06
        self.owner.transfer.expected[-1]['x'] += 1
        self.assertFalse(self.owner._first_run_ready(1.1))

    def test_controller_cap_and_terminal_dwell_are_required(self):
        self.owner.diagnostics.params['WP_SPEED']['value'] = .2
        self.assertFalse(self.owner._first_run_ready(1.1))
        self.owner.diagnostics.params['WP_SPEED']['value'] = .1
        self.owner.session.config['stop_at_endpoint_s'] = 0
        self.assertFalse(self.owner._first_run_ready(1.1))


    def prepare_bench(self):
        owner = self.owner
        owner.reader.lock = threading.RLock()
        owner.reader.clock = lambda: 1.1
        owner.first_run = True
        owner.isolated_auto_phase = 'CLOSED'
        owner.execution_admitted = False
        owner.state, owner.epoch = 'VERIFIED', 2
        owner.session.execution_coverage_confirmed = True
        self.hb = SimpleNamespace(custom_mode=HOLD, base_mode=1)
        owner._hb = lambda now: (now, self.hb)
        owner._nav_valid = lambda now: self.nav_ready
        owner.nav = SimpleNamespace(fault=False, static_revoked=False)
        owner._queue_hold = lambda: self.stops.append('HOLD')
        self.stops = []
        self.nav_ready = False
        return owner

    def test_disarmed_auto_keeps_verified_transfer_and_never_admits_motion(self):
        owner = self.prepare_bench()
        proof = owner.transfer
        owner.begin_isolated_auto()
        owner.tick_isolated_auto(True)
        self.assertEqual(owner.isolated_auto_phase, 'PREPARING')
        self.nav_ready = True
        owner.tick_isolated_auto(True)
        self.assertEqual(owner.isolated_auto_phase, 'READY')
        self.hb.custom_mode = AUTO
        owner.tick_isolated_auto(True)
        self.assertEqual(owner.isolated_auto_phase, 'AUTO_DISARMED')
        self.assertFalse(owner._motion_authorized(1.1))
        with self.assertRaises(Blocked):
            owner.admit_execution()
        self.hb.custom_mode = HOLD
        owner.tick_isolated_auto(True)
        self.assertEqual(owner.isolated_auto_phase, 'FINISHED')
        self.assertIs(owner.transfer, proof)
        self.assertEqual(proof.phase, 'VERIFIED')
        self.hb.custom_mode = AUTO
        owner.tick_isolated_auto(True)
        self.assertFalse(owner.isolated_auto_active())
        with self.assertRaises(Blocked):
            owner.begin_isolated_auto()

    def test_stop_loss_of_pose_and_unexpected_arm_revoke_without_retry(self):
        for reason in ('stop', 'pose', 'arm', 'epoch'):
            with self.subTest(reason=reason):
                owner = self.prepare_bench()
                owner.reader.heartbeat_safety_serial = 2
                owner.begin_isolated_auto()
                self.nav_ready = True
                owner.tick_isolated_auto(True)
                self.hb.custom_mode = AUTO
                owner.tick_isolated_auto(True)
                if reason == 'pose':
                    self.nav_ready = False
                if reason == 'arm':
                    self.hb.base_mode |= 128
                if reason == 'epoch':
                    owner.reader.heartbeat_safety_serial += 1
                owner.tick_isolated_auto(reason != 'stop')
                self.assertEqual(owner.isolated_auto_phase, 'REVOKED')
                self.assertEqual(self.stops, ['HOLD'])
                owner.tick_isolated_auto(True)
                self.assertEqual(self.stops, ['HOLD'])

    def test_existing_writer_and_heartbeat_share_tick_in_disarmed_auto(self):
        owner = self.prepare_bench()
        wire = []
        write = lambda fd, data: wire.append((fd, data)) or len(data)
        nav = ExternalNav(owner.reader, write=write, alignment_check=lambda: True)
        owner.nav = nav
        owner.begin_isolated_auto()
        self.nav_ready = True
        owner.tick_isolated_auto(True)
        self.hb.custom_mode = AUTO
        owner.tick_isolated_auto(True)
        nav.static_writer = lambda pose, now: (
            mav.MAVLink_vision_position_estimate_message(1000000, 0, 0, 0, 0, 0, 0)
            if owner.isolated_auto_active() else None)
        nav.submit(dict(acquired_at=1, source_marker=23, x=0., y=0., z=0., q=[1., 0., 0., 0.]))
        nav.tick(8)
        heartbeat = build_owner_heartbeat(owner.reader.clock, mav.MAVLink(None, srcSystem=255, srcComponent=190),
                                          mav.MAVLink_heartbeat_message(6, 8, 0, 0, 4, 3), write)
        heartbeat(8, owner.isolated_auto_active())
        decoder = mav.MAVLink(None)
        self.assertEqual([(fd, decoder.decode(bytearray(data)).get_msgId()) for fd, data in wire],
                         [(8, 102), (8, 0)])
        owner.tick_isolated_auto(False)
        nav.tick(8)
        heartbeat(8, owner.isolated_auto_active())
        self.assertEqual(len(wire), 2)


if __name__ == '__main__':
    unittest.main()
