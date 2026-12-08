"""Stage D6.1/D6.2. The candidate factory and one Owner runtime."""
from __future__ import annotations

import ast
import sqlite3
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-d3'))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(ROOT / 'deploy_snapshot_20261116' / 'hmi' / 'web_hmi'))

from access_control import PERMISSIONS  # noqa: E402
from integrated_app import (  # noqa: E402
    MISSION_PERMISSIONS,
    PRODUCTION_APP_SHA256,
    create_integrated_app,
)
from mission_backend import MissionState, MockBrakeSink, MockMotionSink  # noqa: E402
from owner_runtime import OwnerRuntime, build_owner_runtime  # noqa: E402
from test_owner_mission import Diagnostics, Optical, Owner, Telemetry, frd  # noqa: E402

ORIGIN = 'http://localhost'
CONFIG = {'PUBLIC_ORIGIN': ORIGIN, 'COOKIE_SECURE': False}
READ = ('status.view', 'telemetry.view', 'audit.view', 'statistics.view')
OPERATOR = (*READ, 'demo.control')


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class MemoryAuth:
    """Session stand-in for the Windows run. authorize() still reads it."""

    def __init__(self):
        self.db = sqlite3.connect(':memory:')
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            'CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT NOT NULL, '
            'password_hash TEXT NOT NULL, role TEXT NOT NULL, active INTEGER NOT NULL, '
            'created REAL NOT NULL, deleted INTEGER NOT NULL DEFAULT 0)'
        )
        self.sessions = {}
        self.db_path = ':memory:'
        self.clock = lambda: 1000.0

    @contextmanager
    def transaction(self):
        yield self.db

    @contextmanager
    def access_lock(self):
        yield

    def session(self, token):
        row = self.sessions.get(token)
        return dict(row) if row else None

    def audit(self, *_args, **_kwargs):
        return 1

    def touch(self, _token):
        return None

    def add(self, token, **session):
        self.sessions[token] = session


class IntegratedAppTests(unittest.TestCase):
    def setUp(self):
        self.owner = Owner()
        self.telemetry = Telemetry()
        self.optical = Optical()
        self.diagnostics = Diagnostics()
        self.clock = Clock()
        self.runtime = build_owner_runtime(
            self.owner, self.telemetry, self.optical, self.diagnostics, self.clock,
        )
        self.auth = MemoryAuth()
        self.auth.add(
            'operator-token', user_id=2, username='operator', role='operator', rank=200,
            permissions=list(OPERATOR), csrf='operator-csrf',
        )
        self.auth.add(
            'observer-token', user_id=3, username='observer', role='observer', rank=100,
            permissions=list(READ), csrf='observer-csrf',
        )
        self.auth.add(
            'telemetry-token', user_id=4, username='telemetry', role='telemetry', rank=100,
            permissions=['telemetry.view'], csrf='telemetry-csrf',
        )
        self.app = create_integrated_app(self.runtime, self.auth, CONFIG)
        self.client = self.app.test_client()

    def test_factory_registers_permissions_and_rejects_the_wrong_role(self):
        permissions = self.app.extensions['route_permissions']
        self.assertEqual({key: permissions[key] for key in MISSION_PERMISSIONS}, MISSION_PERMISSIONS)
        self.assertTrue(set(MISSION_PERMISSIONS.values()) <= set(PERMISSIONS))
        self.assertNotIn('*', permissions.values())
        rules = {rule.rule for rule in self.app.url_map.iter_rules()}
        for path in (
            '/api/mission/status', '/api/mission/prepare', '/api/mission/confirm',
            '/api/mission/start', '/api/mission/cancel', '/api/mission/stop',
            '/api/mission/observation', '/api/mission/scenario',
        ):
            self.assertIn(path, rules)
        names = [func.__name__ for func in self.app.before_request_funcs[None]]
        self.assertLess(names.index('authorize'), names.index('mission_guard'))
        self.assertIs(self.app.extensions['pixhawk_telemetry'], self.telemetry)
        self.assertIs(self.app.extensions['owner_runtime'], self.runtime)
        self.assertIs(self.owner.mission_backend, self.runtime.mission.backend)

        self.assertEqual(self.client.get('/api/mission/status').status_code, 401)
        self._cookie('telemetry-token')
        self.assertEqual(self._post('/api/mission/prepare', csrf='telemetry-csrf').status_code, 403)
        self.assertEqual(self._get().status_code, 403)
        self._cookie('observer-token')
        self.assertEqual(self._get().status_code, 200)
        observer = self._post('/api/mission/prepare', csrf='observer-csrf')
        self.assertEqual(observer.status_code, 403)
        self.assertEqual(observer.get_json()['error'], 'Недостатньо прав.')
        self.assertEqual(self.runtime.mission.backend.state, MissionState.INACTIVE)
        self._cookie('operator-token')
        self.assertEqual(self._post('/api/mission/prepare', csrf='').status_code, 403)
        self.assertEqual(self.runtime.mission.backend.state, MissionState.INACTIVE)
        crossed = self._post('/api/mission/prepare', headers={'Sec-Fetch-Site': 'cross-site'})
        self.assertEqual(crossed.status_code, 403)
        foreign = self._post('/api/mission/prepare', headers={'Origin': 'https://192.168.110.59'})
        self.assertEqual(foreign.status_code, 403)
        self.assertEqual(self.runtime.mission.backend.state, MissionState.INACTIVE)

    def test_index_serves_the_mission_section(self):
        self._cookie('operator-token')
        page = self.client.get('/', headers={'Origin': ORIGIN, 'Sec-Fetch-Site': 'same-origin'})
        self.assertEqual(page.status_code, 200)
        self.assertIn('Автономне завдання', page.get_data(as_text=True))
        self.assertIn('/static/mission_hmi.js', page.get_data(as_text=True))
        script = self.client.get('/static/mission_hmi.js')
        self.assertEqual(script.status_code, 200)
        self.assertIn('hmiFetch', script.get_data(as_text=True))
        section = (ROOT / 'DAY 36' / 'stage-d4' / 'candidate' / 'templates' / 'mission_section.html').read_text(encoding='utf-8')
        for word in ('yaw', 'duty', 'aruco', 'mavlink', 'ekf'):
            self.assertNotIn(word, section.lower())

    def test_prepare_start_cancel_and_existing_stop(self):
        self._cookie('operator-token')
        prepared = self._post('/api/mission/prepare')
        self.assertEqual(prepared.status_code, 200)
        self.assertFalse(prepared.get_json()['real_launch'])
        self.assertIn('CONTROLLED TEST', prepared.get_json()['scenario_a'])
        self.assertIn('BLOCKED', prepared.get_json()['scenario_b'])
        self.assertIn('BLOCKED', prepared.get_json()['scenario_c'])
        cancelled = self._post('/api/mission/cancel')
        self.assertEqual(cancelled.get_json()['phase'], 'Завдання перервано')
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        self.runtime.desk.revoke()
        revoked = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(revoked.status_code, 409)
        self.assertEqual(self.runtime.mission.backend.state, MissionState.PREPARED)
        self._post('/api/mission/cancel')
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        blocked = self._post('/api/mission/start', {'confirm_token': token, 'arm': True, 'real_output': True})
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(self.runtime.mission.backend.state, MissionState.PREPARED)
        started = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(started.status_code, 200)
        self.assertEqual(started.get_json()['phase'], 'Рух до TARGET')
        repeat = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(repeat.status_code, 409)
        stopped = self._post('/api/mission/stop')
        self.assertEqual(stopped.status_code, 200)
        self.assertTrue(self.owner.stop_latch)
        self.assertEqual(self.runtime.mission.backend.state, MissionState.ABORTED)
        self.assertEqual(stopped.get_json()['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.assertEqual(self.runtime.mission.backend.arm_calls, 0)
        self.assertEqual(self.runtime.mission.backend.release_calls, 0)
        self.assertEqual(self.runtime.mission.backend.reset_calls, 0)

    def test_optical_chain_unknown_velocity_and_reverse(self):
        self._cookie('operator-token')
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        self._post('/api/mission/start', {'confirm_token': token})
        self._publish(70.0, 0.0, 20000)
        first = self.runtime.cycle(70.05)
        self.assertEqual(first['production_velocity'], 'UNCONFIRMED')
        body = self._get().get_json()
        self.assertIn('невідома', body['optical'])
        self.assertEqual(body['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        for key in ('along_m', 'sink_duty', 'yaw', 'marker', 'forward_m_s', 'mavlink', 'ekf'):
            self.assertNotIn(key, body)
        stamp, boot, x = 70.1, 20100, 0.0
        for hold in (0.0, 0.0):
            self._publish(stamp, hold, boot)
            self.runtime.cycle(stamp + 0.05)
            stamp, boot = stamp + 0.1, boot + 100
        x = 0.08
        while x < 1.92 + 1e-9:
            self._publish(stamp, x, boot)
            self.runtime.cycle(stamp + 0.05)
            x = round(x + 0.08, 10)
            stamp, boot = stamp + 0.1, boot + 100
        for hold in (1.96, 1.96):
            self._publish(stamp, hold, boot)
            self.runtime.cycle(stamp + 0.05)
            stamp, boot = stamp + 0.1, boot + 100
        view = self._get().get_json()
        self.assertEqual(view['target_point'], 'Цільову точку досягнуто')
        self.assertEqual(view['return_blocked'], 'Повернення заблоковано')
        self.assertEqual(view['completion'], 'Завершення завдання не підтверджено')
        self.assertEqual(view['phase'], 'Очікування зупинки')
        self.assertNotEqual(self.runtime.mission.backend.state, MissionState.COMPLETED)
        self.assertEqual(list(self.runtime.mission.backend.controller.waypoints), [0.0, 2.0, 0.0])
        self.assertTrue(all(0.0 <= duty <= 0.02 for duty in self.runtime.mission.backend.sink.writes))
        self.assertEqual(self.runtime.cycles > 1, True)

    def test_observation_invalidation_and_no_resume(self):
        self._cookie('operator-token')
        mission_id = self._post('/api/mission/prepare').get_json()['mission_id']
        recorded = self._post('/api/mission/observation', {
            'mission_id': mission_id, 'checkpoint': 'TARGET', 'left': True, 'right': False,
            'position': 'притиснуті', 'fault_note': 'праве не прилягає',
        })
        self.assertEqual(recorded.status_code, 200)
        self.assertEqual(recorded.get_json()['operator_recorded'], 'Операторський огляд зафіксовано')
        self.assertFalse(self.owner.movement_allowed)
        self.assertFalse(self.owner.stop_latch)
        self.assertEqual(self.runtime.mission.backend.brake_state, 'UNKNOWN')
        denied = self._post('/api/mission/observation', {
            'mission_id': mission_id, 'checkpoint': 'TARGET', 'left': True, 'right': True,
            'position': 'притиснуті', 'movement_allowed': True,
        })
        self.assertEqual(denied.status_code, 409)
        self.assertFalse(self.owner.movement_allowed)
        self.runtime.mission.backend.brake_request = 'APPLY'
        self.assertEqual(self._get().get_json()['operator_recorded'], 'Операторський огляд не актуальний')
        self.assertEqual(self._get().get_json()['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.runtime.mission.backend.brake_request = None
        self._post('/api/mission/observation', {
            'mission_id': mission_id, 'checkpoint': 'TARGET', 'left': True, 'right': True,
            'position': 'не видно', 'fault_note': '',
        })
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        before = self.runtime.generation
        self.runtime.lose_ipc()
        self.assertGreater(self.runtime.generation, before)
        lost = self._get().get_json()
        self.assertEqual(lost['connection'], 'Зв’язок втрачено')
        self.assertEqual(lost['operator_recorded'], 'Операторський огляд не актуальний')
        self.runtime.reconnect()
        resumed = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(resumed.status_code, 409)
        self.assertEqual(resumed.get_json()['error'], 'Після відновлення зв’язку потрібна нова підготовка')
        self.assertFalse(self._get().get_json()['auto_resume'])
        self.assertEqual(self.runtime.mission.backend.state, MissionState.PREPARED)
        self._publish(80.0, 0.0, 30000)
        self.runtime.cycle(80.05)
        self._post('/api/mission/cancel')
        self._post('/api/mission/prepare')
        fresh_id = self._get().get_json()['mission_id']
        self._post('/api/mission/observation', {
            'mission_id': fresh_id, 'checkpoint': 'HOME', 'left': False, 'right': False,
            'position': 'не видно', 'fault_note': '',
        })
        self._publish(81.0, 0.0, 100)
        self.runtime.cycle(81.05)
        self.assertEqual(self._get().get_json()['operator_recorded'], 'Операторський огляд не актуальний')
        self.assertEqual(self._get().get_json()['session_valid'], 'Сеанс Owner/FC: нечинний')

    def test_one_runtime_mock_outputs_and_shutdown(self):
        with self.assertRaises(Exception):
            OwnerRuntime(self.owner, Telemetry(), Optical())
        self.assertIs(type(self.runtime.mission.backend.sink), MockMotionSink)
        self.assertIs(type(self.runtime.mission.backend.brakes), MockBrakeSink)
        self.assertFalse(self.runtime.mission.real_output_enabled)
        self.assertEqual(self.telemetry.started, 0)
        self.assertEqual(self.optical.calls, [])
        self.assertFalse(self.optical.tx)
        self.runtime.close()
        self.assertTrue(self.owner.stop_latch)
        self.assertTrue(self.runtime.closed)
        with self.assertRaises(RuntimeError):
            self.runtime.cycle(90.0)
        self.assertFalse(self.runtime.mission.backend.admission_valid)
        self.assertIn(self.runtime.mission.backend.state, (MissionState.INACTIVE, MissionState.ABORTED))
        for path in (HERE / 'owner_runtime.py', HERE / 'integrated_app.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.append(node.module.split('.')[0])
            for banned in ('serial', 'pymavlink', 'mavutil', 'cv2', 'RPi', 'gpio'):
                self.assertNotIn(banned, imported)
        self.assertEqual(len(PRODUCTION_APP_SHA256), 64)

    def _cookie(self, token):
        self.client.set_cookie('ugv_session', token)

    def _post(self, path, body=None, csrf='operator-csrf', headers=None):
        sent = {'Origin': ORIGIN, 'Sec-Fetch-Site': 'same-origin', 'X-CSRF-Token': csrf}
        if headers:
            sent.update(headers)
        return self.client.post(path, json=body or {}, headers=sent)

    def _get(self):
        return self.client.get('/api/mission/status', headers={'Origin': ORIGIN, 'Sec-Fetch-Site': 'same-origin'})

    def _publish(self, stamp, x, boot):
        self.optical.fresh = True
        self.optical.reason = 'VALID_POSE'
        self.optical.pose = frd(x, stamp)
        self.telemetry.put(stamp, boot)
        self.telemetry.beat(stamp)


if __name__ == '__main__':
    unittest.main()
