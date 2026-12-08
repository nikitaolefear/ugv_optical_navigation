"""Stage D4/D5 production HMI candidate. Existing session, one OwnerMission."""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-d3'))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))
sys.path.insert(0, str(ROOT / 'DAY 34' / 'patches' / 'linear-motion'))

from flask import Flask, g, request  # noqa: E402
from hmi_mission import CANDIDATE, MissionHmi, register  # noqa: E402
from linear_controller import VESC_DUTY_LIMIT  # noqa: E402
from mission_backend import MissionState, MockBrakeSink, MockMotionSink  # noqa: E402
from test_owner_mission import Diagnostics, Optical, Owner, Telemetry, frd  # noqa: E402

CSRF = 'd4-csrf-token'
PRODUCTION_INDEX = ROOT / 'deploy_snapshot_20261116' / 'hmi' / 'web_hmi' / 'templates' / 'index.html'
HIDDEN = ('along_m', 'sink_duty', 'yaw', 'marker', 'forward_m_s', 'right_m_s', 'mavlink', 'ekf')
BANNED_IMPORTS = (
    'serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio',
    'fcntl', 'termios', 'pixhawk_telemetry', 'cv2',
)


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class HmiMissionTests(unittest.TestCase):
    def setUp(self):
        self.owner = Owner()
        self.telemetry = Telemetry()
        self.optical = Optical()
        self.diagnostics = Diagnostics()
        self.mission = __import__('owner_mission', fromlist=['OwnerMission']).OwnerMission(
            self.owner, self.telemetry, self.optical, self.diagnostics,
        )
        self.clock = Clock()
        self.desk = MissionHmi(self.mission, self.clock)
        app = Flask(__name__)
        app.config['TESTING'] = True

        @app.before_request
        def load_session():
            if request.cookies.get('ugv_session') == 'ok':
                g.session = {'user_id': 1, 'csrf': CSRF}
            else:
                g.session = None

        register(app, self.desk)
        self.client = app.test_client()

    def test_candidate_reuses_production_page(self):
        page = (CANDIDATE / 'templates' / 'index.html').read_text(encoding='utf-8')
        section = (CANDIDATE / 'templates' / 'mission_section.html').read_text(encoding='utf-8')
        script = (CANDIDATE / 'static' / 'mission_hmi.js').read_text(encoding='utf-8')
        production = PRODUCTION_INDEX.read_text(encoding='utf-8')
        self.assertIn('mission_section.html', page)
        self.assertIn('/static/mission_hmi.js?v=day36-d4', page)
        self.assertIn('account.js', page)
        self.assertIn('csrf-token', page)
        self.assertIn('id="connection"', page)
        self.assertIn('id="linear-duty"', page)
        self.assertNotIn('mission_hmi.js', production)
        self.assertNotIn('mission_section.html', production)
        self.assertIn('hmiFetch', script)
        self.assertNotIn('function hmiFetch', script)
        self.assertNotIn('demo_app', script)
        for word in ('yaw', 'duty', 'aruco', 'mavlink', 'ekf', 'along_m', 'sink_duty'):
            self.assertNotIn(word, section.lower())
            self.assertNotIn(word, script.lower())
        for label in ('scenario_a', 'scenario_b', 'scenario_c', 'brake_physical', 'operator_recorded', 'return_blocked', 'completion'):
            self.assertIn(f'id="mission-{label}"', section)
        self.assertFalse((HERE / 'demo_app.py').exists())

    def test_auth_and_csrf(self):
        bare = self.client.get('/api/mission/status')
        self.assertEqual(bare.status_code, 401)
        self.client.set_cookie('ugv_session', 'ok')
        denied = self.client.post('/api/mission/prepare', json={})
        self.assertEqual(denied.status_code, 403)
        wrong = self.client.post('/api/mission/prepare', json={}, headers={'X-CSRF': CSRF})
        self.assertEqual(wrong.status_code, 403)
        allowed = self.client.get('/api/mission/status')
        self.assertEqual(allowed.status_code, 200)
        prepared = self._post('/api/mission/prepare')
        self.assertEqual(prepared.status_code, 200)
        self.assertEqual(prepared.get_json()['real_launch'], False)

    def test_prepare_start_cancel_and_repeat_start(self):
        self._post('/api/mission/prepare')
        confirmed = self._post('/api/mission/confirm')
        token = confirmed.get_json()['confirm_token']
        self.assertEqual(confirmed.get_json()['phase'], 'Підтвердьте запуск')
        started = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(started.status_code, 200)
        body = started.get_json()
        self.assertEqual(body['phase'], 'Рух до TARGET')
        self.assertFalse(body['real_launch'])
        self.assertFalse(body['auto_resume'])
        self.assertEqual(body['live_mission'], 'LIVE MISSION: BLOCKED')
        self.assertNotIn('confirm_token', body['phase'])
        repeat = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(repeat.status_code, 409)
        self.assertEqual(repeat.get_json()['error'], 'Повторний START відхилено')
        self.assertEqual(self.mission.backend.arm_calls, 0)
        self.assertIs(type(self.mission.backend.sink), MockMotionSink)
        self.assertIs(type(self.mission.backend.brakes), MockBrakeSink)

        other = self._fresh_desk()
        other._post('/api/mission/prepare')
        cancelled = other._post('/api/mission/cancel')
        self.assertEqual(cancelled.get_json()['phase'], 'Завдання перервано')
        blocked = other._post('/api/mission/start', {'confirm_token': 'none'})
        self.assertEqual(blocked.status_code, 409)
        self.assertNotEqual(other.mission.backend.state, MissionState.RUNNING)

    def test_physical_start_is_rejected(self):
        rejected = self._post('/api/mission/prepare', {'real_output': True, 'arm': True, 'duty': 0.02})
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(rejected.get_json()['error'], 'Physical mission blocked')
        self.assertEqual(self.mission.backend.state, MissionState.INACTIVE)
        self.assertEqual(self.mission.backend.arm_calls, 0)
        self.assertFalse(self.mission.real_output_enabled)
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        armed = self._post('/api/mission/start', {'confirm_token': token, 'release': True})
        self.assertEqual(armed.status_code, 409)
        self.assertEqual(self.mission.backend.state, MissionState.PREPARED)
        self.assertEqual(self.telemetry.started, 0)
        self.assertEqual(self.optical.calls, [])
        self.assertFalse(self.optical.tx)

    def test_admission_revoked_between_confirm_and_start(self):
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        self.desk.revoke()
        started = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(started.status_code, 409)
        self.assertEqual(started.get_json()['error'], 'Допуск відкликано')
        self.assertEqual(self.mission.backend.state, MissionState.PREPARED)
        self.clock.now += 16.0
        self._get()
        expired = self._fresh_desk()
        expired._post('/api/mission/prepare')
        old = expired._post('/api/mission/confirm').get_json()['confirm_token']
        expired.clock.now += 16.0
        expired._get()
        late = expired._post('/api/mission/start', {'confirm_token': old})
        self.assertEqual(late.status_code, 409)
        self.assertEqual(late.get_json()['error'], 'Підтвердження прострочене')
        self.assertEqual(expired.mission.backend.state, MissionState.PREPARED)

    def test_stop_uses_existing_latch_without_a_new_reset(self):
        self._post('/api/mission/prepare')
        stopped = self._post('/api/mission/stop', {})
        self.assertEqual(stopped.status_code, 200)
        body = stopped.get_json()
        self.assertTrue(self.owner.stop_latch)
        self.assertEqual(self.mission.backend.state, MissionState.ABORTED)
        self.assertEqual(body['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.assertEqual(body['stop_delivery'], 'Доставка STOP не підтверджена')
        self.assertIn('не є фізичною зупинкою', body['still'])
        self.mission.backend.ack_accepted = True
        self.assertEqual(self._get()['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        again = self._post('/api/mission/start', {'confirm_token': 'again'})
        self.assertEqual(again.status_code, 409)
        self.assertEqual(self.mission.backend.reset_calls, 0)
        self.assertFalse(self.owner.movement_allowed)
        self.desk.set_link(False)
        unavailable = self._post('/api/mission/stop', {})
        self.assertEqual(unavailable.status_code, 409)
        self.assertEqual(unavailable.get_json()['error'], 'STOP з планшета недоступний')

    def test_three_scenarios_stay_separate(self):
        prepared = self._post('/api/mission/prepare')
        body = prepared.get_json()
        self.assertIn('CONTROLLED TEST', body['scenario_a'])
        self.assertIn('BLOCKED', body['scenario_b'])
        self.assertIn('BLOCKED', body['scenario_c'])
        self.assertIn('TARGET → HOME', body['scenario_b'])
        self.assertFalse(self.mission.backend.controller is None)
        before = list(self.mission.backend.controller.waypoints)
        selected = self._post('/api/mission/scenario', {'scenario': 'B'})
        self.assertEqual(list(self.mission.backend.controller.waypoints), before)
        self.assertEqual(selected.get_json()['scenario_b'], body['scenario_b'])
        self._post('/api/mission/scenario', {'scenario': 'C'})
        self.assertEqual(list(self.mission.backend.controller.waypoints), [0.0, 2.0, 0.0])
        self.assertEqual(self.mission.backend.state, MissionState.PREPARED)
        self.assertNotIn('Повернення до HOME', ' '.join(str(value) for value in selected.get_json().values()))

    def test_operator_observation_does_not_clear_interlocks(self):
        prepared = self._post('/api/mission/prepare').get_json()
        recorded = self._post('/api/mission/observation', {
            'mission_id': prepared['mission_id'],
            'checkpoint': 'TARGET',
            'left': True,
            'right': False,
            'position': 'притиснуті',
            'fault_note': 'праве не прилягає',
        })
        body = recorded.get_json()
        self.assertEqual(recorded.status_code, 200)
        self.assertEqual(body['operator_recorded'], 'Операторський огляд зафіксовано')
        self.assertEqual(body['checkpoint'], 'TARGET')
        self.assertEqual(body['left_brake'], 'підтверджено')
        self.assertEqual(body['right_brake'], 'не підтверджено')
        self.assertEqual(body['observed_position'], 'притиснуті')
        self.assertEqual(body['fault_note'], 'праве не прилягає')
        self.assertEqual(body['session_valid'], 'Сеанс Owner/FC: чинний')
        self.assertEqual(body['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.assertFalse(self.owner.movement_allowed)
        self.assertFalse(self.owner.stop_latch)
        self.assertFalse(self.owner.inhibit_blocked())
        self.assertEqual(self.mission.backend.brake_state, 'UNKNOWN')
        self.assertFalse(self.mission.brake_report(self.mission._stationary_result())['operator_observation_is_feedback'])
        self.assertEqual(self.mission.backend.arm_calls, 0)
        denied = self._post('/api/mission/observation', {
            'mission_id': prepared['mission_id'],
            'checkpoint': 'TARGET',
            'left': True,
            'right': True,
            'position': 'притиснуті',
            'movement_allowed': True,
            'stop_latch': False,
        })
        self.assertEqual(denied.status_code, 409)
        self.assertFalse(self.owner.movement_allowed)
        self.assertEqual(self._get()['operator_recorded'], 'Операторський огляд зафіксовано')

    def test_observation_invalidation(self):
        mission_id = self._post('/api/mission/prepare').get_json()['mission_id']
        self._observe(mission_id)
        self.mission.backend.brake_request = 'APPLY'
        changed = self._get()
        self.assertEqual(changed['operator_recorded'], 'Операторський огляд не актуальний')
        self.assertEqual(changed['apply_request'], 'Запит APPLY')
        self.assertEqual(changed['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.assertFalse(self.owner.movement_allowed)
        self.assertFalse(self.owner.stop_latch)
        self.mission.backend.brake_request = None
        self._observe(mission_id)
        self.diagnostics.pwm['servo5_raw_us'] = 1400
        self.assertEqual(self._get()['operator_recorded'], 'Операторський огляд не актуальний')
        self.assertEqual(self._get()['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.diagnostics.pwm['servo5_raw_us'] = 999
        self._observe(mission_id)
        self.desk.set_link(False)
        lost = self._get()
        self.assertEqual(lost['operator_recorded'], 'Операторський огляд не актуальний')
        self.assertEqual(lost['connection'], 'Зв’язок втрачено')
        self.assertFalse(self.owner.movement_allowed)
        self.desk.set_link(True)
        self._observe(mission_id)
        boot = self.mission.velocity._boot
        boot.observe(8000)
        self.assertEqual(self._get()['session_valid'], 'Сеанс Owner/FC: чинний')
        boot.observe(40)
        self.assertEqual(self._get()['operator_recorded'], 'Операторський огляд не актуальний')
        self.assertEqual(self._get()['session_valid'], 'Сеанс Owner/FC: нечинний')
        self.assertEqual(self.mission.backend.state, MissionState.PREPARED)

    def test_reverse_unknown_brakes_and_no_completion(self):
        self._post('/api/mission/prepare')
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        self._post('/api/mission/start', {'confirm_token': token})
        stamp, boot, x = 70.0, 20000, 0.0
        for hold in (0.0, 0.0):
            self._publish(stamp, hold, boot)
            self.mission.cycle(stamp + 0.05)
            stamp, boot = stamp + 0.1, boot + 100
        x = 0.08
        while x < 1.92 + 1e-9:
            self._publish(stamp, x, boot)
            self.mission.cycle(stamp + 0.05)
            x = round(x + 0.08, 10)
            stamp, boot = stamp + 0.1, boot + 100
        for hold in (1.96, 1.96):
            self._publish(stamp, hold, boot)
            self.mission.cycle(stamp + 0.05)
            stamp, boot = stamp + 0.1, boot + 100
        body = self._get()
        self.assertEqual(body['target_point'], 'Цільову точку досягнуто')
        self.assertEqual(body['return_blocked'], 'Повернення заблоковано')
        self.assertEqual(body['completion'], 'Завершення завдання не підтверджено')
        self.assertEqual(body['phase'], 'Очікування зупинки')
        self.assertEqual(body['brake_physical'], 'Фізичний стан гальм: UNKNOWN')
        self.assertNotEqual(self.mission.backend.state, MissionState.COMPLETED)
        self.assertEqual(self.mission.backend.sink.duty, 0.0)
        self.assertTrue(all(0.0 <= duty <= 0.02 for duty in self.mission.backend.sink.writes))
        self.assertEqual(list(self.mission.backend.controller.waypoints), [0.0, 2.0, 0.0])
        self.assertIn('BLOCKED', body['scenario_c'])
        for key in HIDDEN:
            self.assertNotIn(key, body)
        self.mission.backend.state = MissionState.COMPLETED
        forced = self.desk.view()
        self.assertEqual(forced['phase'], 'Завершення завдання не підтверджено')
        self.assertNotIn('Завдання завершено', forced.values())

    def test_reload_reconnect_and_no_resume(self):
        first = self._post('/api/mission/prepare').get_json()
        second = self._get()
        self.assertEqual(first['mission_id'], second['mission_id'])
        self.assertEqual(second['phase'], 'Готовий до запуску')
        self.assertFalse(second['auto_resume'])
        token = self._post('/api/mission/confirm').get_json()['confirm_token']
        self.desk.set_link(False)
        self.desk.set_link(True)
        resumed = self._post('/api/mission/start', {'confirm_token': token})
        self.assertEqual(resumed.status_code, 409)
        self.assertEqual(resumed.get_json()['error'], 'Після відновлення зв’язку потрібна нова підготовка')
        self.assertEqual(self.mission.backend.state, MissionState.PREPARED)
        self.assertFalse(self._get()['auto_resume'])
        self.clock.now += 2.0
        stale = self._post('/api/mission/confirm')
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.get_json()['error'], 'Дані застарілі')

    def test_no_real_actuator_imports_and_stage_b_limit(self):
        tree = ast.parse((HERE / 'hmi_mission.py').read_text(encoding='utf-8'))
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module.split('.')[0])
        for banned in BANNED_IMPORTS:
            self.assertNotIn(banned, imported)
        self.assertEqual(VESC_DUTY_LIMIT, 0.02)
        self.assertIs(type(self.mission.backend.sink), MockMotionSink)
        self.assertIs(type(self.mission.backend.brakes), MockBrakeSink)
        self.assertEqual(self.mission.backend.arm_calls, 0)
        self.assertEqual(self.mission.backend.release_calls, 0)
        self.assertEqual(self.mission.backend.reset_calls, 0)

    def _post(self, path, body=None):
        self.client.set_cookie('ugv_session', 'ok')
        return self.client.post(path, json=body or {}, headers={'X-CSRF-Token': CSRF})

    def _get(self):
        self.client.set_cookie('ugv_session', 'ok')
        reply = self.client.get('/api/mission/status')
        self.assertEqual(reply.status_code, 200)
        return reply.get_json()

    def _observe(self, mission_id):
        reply = self._post('/api/mission/observation', {
            'mission_id': mission_id,
            'checkpoint': 'TARGET',
            'left': True,
            'right': True,
            'position': 'не видно',
            'fault_note': '',
        })
        self.assertEqual(reply.status_code, 200, reply.get_json())
        return reply.get_json()

    def _publish(self, stamp, x, boot):
        self.optical.fresh = True
        self.optical.reason = 'VALID_POSE'
        self.optical.pose = frd(x, stamp)
        self.telemetry.put(stamp, boot)
        self.telemetry.beat(stamp)

    def _fresh_desk(self):
        probe = HmiMissionTests()
        probe.setUp()
        return probe


if __name__ == '__main__':
    unittest.main()
