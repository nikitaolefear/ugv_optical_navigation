"""Stage C4 tablet mission tests. Isolated desk only."""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'DAY 36' / 'stage-c1'))

from mission_backend import MockBrakeSink, MockMotionSink  # noqa: E402
from mission_service import MissionDesk, MissionRejected  # noqa: E402
from mission_view import OPERATOR_FIELDS, operator_view  # noqa: E402

FORBIDDEN = ('yaw', 'duty', 'aruco', 'ekf', 'mavlink', 'along_m', 'sink_duty')


class Clock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


def desk():
    clock = Clock()
    item = MissionDesk(clock)
    item.mark_poll()
    token, csrf = item.open_session()
    return item, clock, token, csrf


class MissionHmiTests(unittest.TestCase):
    def test_backend_states_are_ukrainian(self):
        cases = (
            ({'state': 'inactive', 'reached': []}, 'Не готовий'),
            ({'state': 'prepared', 'reached': []}, 'Готовий до запуску'),
            ({'state': 'running', 'reached': [0.0], 'note': 'TRACKING', 'reason': '', 'reverse_admitted': False}, 'Рух до TARGET'),
            ({'state': 'running', 'reached': [0.0], 'note': 'WAIT_STOP_BEFORE_REVERSAL', 'reason': '', 'reverse_admitted': False}, 'Очікування зупинки'),
            ({'state': 'running', 'reached': [0.0, 2.0], 'note': 'REVERSE_BLOCKED', 'reason': 'REVERSE_BLOCKED_PENDING_ACCEPTANCE', 'reverse_admitted': False}, 'Очікування зупинки'),
            ({'state': 'completed', 'reached': [0.0, 2.0, 0.0]}, 'Завдання завершено'),
            ({'state': 'aborted', 'reached': []}, 'Завдання перервано'),
            ({'state': 'fault', 'reached': []}, 'Несправність'),
        )
        for status, label in cases:
            view = operator_view(status, {'link_up': True, 'owner_up': True, 'telemetry_fresh': True})
            self.assertEqual(view['phase'], label)
        blocked = operator_view(cases[4][0], {'link_up': True, 'owner_up': True, 'telemetry_fresh': True})
        self.assertIn('заблоковане', blocked['reverse_text'])
        self.assertFalse(blocked['route_complete'])
        self.assertNotEqual(blocked['phase'], 'Повернення до HOME')
        self.assertNotEqual(blocked['phase'], 'Завдання завершено')

    def test_server_blocks_start(self):
        item, clock, token, csrf = desk()
        item.prepare(token, csrf)
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, 'missing')
        self.assertFalse(item.view()['real_launch'])
        self.assertIn('BLOCKED', item.view()['live_mission'])
        self.assertIn('заблоковано', item.view()['start_block'])
        clock.now += 5
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, 'missing')
        item.mark_poll()
        with self.assertRaises(MissionRejected):
            item.start('nope', csrf, 'missing')

    def test_revoked_between_prepare_and_start(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        token_value = item.view()['confirm_token']
        item.revoke()
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, token_value)
        self.assertEqual(item.backend.state.value, 'prepared')
        self.assertEqual(item.backend.sink.duty, 0.0)

    def test_repeat_start(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        stamp = item.stamp()
        item.start(token, csrf, item.view()['confirm_token'])
        with self.assertRaises(MissionRejected):
            item.prepare(token, csrf)
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, 'again')
        self.assertEqual(item.stamp(), stamp)
        self.assertEqual(item.backend.state.value, 'running')

    def test_stop_during_confirmation(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        status = item.stop(token, csrf)
        self.assertEqual(status['phase'], 'Завдання перервано')
        self.assertEqual(status['stop_request'], 'Запит STOP надіслано')
        self.assertEqual(item.owner.stop_requests, 1)
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, 'late')
        self.assertEqual(item.backend.sink.duty, 0.0)

    def test_stop_ack_is_not_physical(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.stop(token, csrf)
        item.note_ack()
        status = item.view()
        self.assertEqual(status['stop_delivery'], 'Доставка STOP не підтверджена')
        self.assertEqual(status['still'], 'Нерухомість не підтверджено')
        self.assertEqual(status['brakes'], 'Стан гальм: UNKNOWN')
        self.assertNotIn('APPLY', status['brakes'])
        self.assertNotIn('RELEASE', status['brakes'])
        self.assertTrue(item.backend.ack_accepted)
        self.assertEqual(item.backend.status()['physical_stop'], 'UNKNOWN')

    def test_link_loss_blocks_start_and_stop(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.set_link(False)
        view = item.view()
        self.assertEqual(view['connection'], 'Зв’язок втрачено')
        self.assertFalse(view['start_allowed'])
        self.assertEqual(view['stop_tablet'], 'STOP з планшета недоступний')
        with self.assertRaises(MissionRejected):
            item.confirm(token, csrf)
        with self.assertRaises(MissionRejected):
            item.stop(token, csrf)

    def test_reload_keeps_server_mission(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        item.start(token, csrf, item.view()['confirm_token'])
        stamp = item.stamp()
        first = item.view()
        second = item.view()
        self.assertEqual(first['phase'], second['phase'])
        self.assertEqual(item.stamp(), stamp)
        self.assertFalse(second['auto_resume'])

    def test_no_automatic_resume(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        item.start(token, csrf, item.view()['confirm_token'])
        item.tick({'fresh': False})
        self.assertEqual(item.backend.state.value, 'fault')
        item.set_link(False)
        item.set_link(True)
        item.mark_poll()
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, 'again')
        self.assertEqual(item.backend.state.value, 'fault')
        self.assertEqual(item.view()['phase'], 'Несправність')
        self.assertFalse(item.view()['auto_resume'])
        self.assertFalse(item.view()['real_launch'])

    def test_operator_payload_hides_numbers(self):
        item, _clock, token, csrf = desk()
        item.prepare(token, csrf)
        view = item.view()
        self.assertEqual(set(view), set(OPERATOR_FIELDS))
        blob = ' '.join(str(value).lower() for value in view.values())
        for word in FORBIDDEN:
            self.assertNotIn(word, blob)
        page = (HERE / 'tablet_mission.html').read_text(encoding='utf-8').lower()
        script = (HERE / 'mission_panel.js').read_text(encoding='utf-8').lower()
        for word in FORBIDDEN:
            self.assertNotIn(word, page)
            self.assertNotIn(word, script)
        self.assertNotIn('повернення до home', script)

    def test_expired_confirmation_and_stale_poll(self):
        item, clock, token, csrf = desk()
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        confirm = item.view()['confirm_token']
        clock.now += 16
        item.mark_poll()
        with self.assertRaises(MissionRejected):
            item.start(token, csrf, confirm)
        self.assertEqual(item.backend.state.value, 'prepared')
        item.mark_poll()
        clock.now += 2
        with self.assertRaises(MissionRejected):
            item.confirm(token, csrf)

    def test_mock_isolation(self):
        item, _clock, token, csrf = desk()
        self.assertIs(type(item.backend.sink), MockMotionSink)
        self.assertIs(type(item.backend.brakes), MockBrakeSink)
        item.prepare(token, csrf)
        item.confirm(token, csrf)
        item.start(token, csrf, item.view()['confirm_token'])
        self.assertFalse(item.backend.status()['real_hardware'])
        self.assertLessEqual(max(abs(value) for value in item.backend.sink.writes), 0.02)
        for path in (HERE / 'mission_service.py', HERE / 'demo_app.py', HERE / 'mission_view.py'):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            imported = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.extend(alias.name.split('.')[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported.append(node.module.split('.')[0])
            for banned in ('serial', 'pymavlink', 'mavutil', 'vesc', 'RPi', 'gpio', 'pigpio'):
                self.assertNotIn(banned, imported)


if __name__ == '__main__':
    unittest.main()
