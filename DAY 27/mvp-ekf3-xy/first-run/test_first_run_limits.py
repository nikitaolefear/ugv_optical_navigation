import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace

from disarm_control.log_disarmed import FAILSAFE_BASELINE, FAILSAFE_TARGET, GUARDS, Refused, execute_failsafe
from disarm_control.log_queue import LogQueue, identity, mav
from navigation.dynamic_mission import OwnerEvidence, compile_leg
from navigation.mission_owner import MissionOwner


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
        expected = compile_leg(dict(start_m=0, target_m=.5, reverse=False),
                               cfg, OwnerEvidence(home=origin, origin=origin))
        self.owner = MissionOwner.__new__(MissionOwner)
        self.owner.session = SimpleNamespace(config=cfg)
        self.owner.transfer = SimpleNamespace(phase='VERIFIED', expected=expected)
        self.owner.reader = SimpleNamespace(heartbeat_safety_serial=2)
        self.owner.diagnostics = SimpleNamespace(
            readback_epoch=2, local_position=dict(at=1., vn_mps=.06, ve_mps=.06),
            params=dict(WP_SPEED={'value': .1}, WP_RADIUS={'value': .1}))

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


if __name__ == '__main__':
    unittest.main()
