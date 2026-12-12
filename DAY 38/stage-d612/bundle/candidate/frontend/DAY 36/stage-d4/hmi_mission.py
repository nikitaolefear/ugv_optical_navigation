"""Mission section for the existing WEB HMI.

Register this on the current Flask app. It uses that app's session and the
X-CSRF-Token header already sent by account.js hmiFetch. It does not open a
port, change TLS, or construct an Owner. Physical start stays blocked.
"""
from __future__ import annotations

import hmac
import secrets
import sys
from pathlib import Path

from flask import Flask, g, jsonify, request

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-d3'))
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-c1'))

from mission_backend import MissionRejected as BackendRejected  # noqa: E402
from owner_mission import FORWARD_ACCEPTANCE, OwnerMission  # noqa: E402

CONFIRM_S = 15.0
STALE_S = 1.5
HERE = Path(__file__).resolve().parent
CANDIDATE = HERE / 'candidate'
REJECTED_BODY = (
    'arm', 'release', 'reset', 'set_mode', 'tx', 'real_output', 'duty',
    'brake_physical', 'brake_state', 'movement_allowed', 'stop_latch', 'inhibit',
    'x', 'y', 'yaw',
)
POSITIONS = ('притиснуті', 'не притиснуті', 'не видно')


class MissionRejected(Exception):
    pass


class MissionHmi:
    def __init__(self, mission: OwnerMission, clock):
        if not isinstance(mission, OwnerMission):
            raise MissionRejected('Existing OwnerMission is required')
        self.mission = mission
        self.clock = clock
        self._confirm = None
        self._revoked = False
        self._stop_sent = False
        self._link = True
        self._poll_at = None
        self._reconnect_block = False
        self._observation = None

    def prepare(self):
        self._require_link()
        self.mission.prepare()
        self._confirm = None
        self._revoked = False
        self._stop_sent = False
        self._reconnect_block = False
        self._poll_at = self.clock()
        return self.view()

    def confirm(self):
        self._require_ready()
        if self._revoked or _latched(self.mission.owner):
            raise MissionRejected('Допуск відкликано')
        if self.mission.backend.state.value != 'prepared':
            raise MissionRejected('START потребує підготовлену місію')
        token = secrets.token_hex(16)
        self._confirm = (token, self.mission.backend.mission_id, self.clock() + CONFIRM_S)
        self._poll_at = self.clock()
        return self.view()

    def start(self, token):
        self._require_ready()
        if self._reconnect_block:
            raise MissionRejected('Після відновлення зв’язку потрібна нова підготовка')
        if self.mission.backend.state.value == 'running':
            raise MissionRejected('Повторний START відхилено')
        if self._revoked or _latched(self.mission.owner):
            raise MissionRejected('Допуск відкликано')
        issued = self._confirm
        if issued is None or not isinstance(token, str) or not hmac.compare_digest(token, issued[0]):
            raise MissionRejected('Підтвердження прострочене')
        if self.clock() > issued[2]:
            raise MissionRejected('Підтвердження прострочене')
        if issued[1] != self.mission.backend.mission_id:
            raise MissionRejected('Підтвердження не для цієї місії')
        self.mission.start()
        self._confirm = None
        self._poll_at = self.clock()
        return self.view()

    def cancel(self):
        self._confirm = None
        if self.mission.backend.state.value in ('prepared', 'admitted'):
            self.mission.backend.cancel()
        return self.view()

    def stop(self):
        if not self._link:
            raise MissionRejected('STOP з планшета недоступний')
        self._confirm = None
        self.mission.stop()
        self._stop_sent = True
        return self.view()

    def revoke(self):
        self._revoked = True
        self._confirm = None

    def set_link(self, up):
        up = bool(up)
        if self._link and not up:
            self.mission.velocity.note_reconnect()
            self._reconnect_block = True
            self._confirm = None
        self._link = up

    def select_scenario(self, _name):
        """Scenarios are displayed. They do not replace the primary route."""
        return self.view()

    def observe(self, body):
        if not isinstance(body, dict):
            raise MissionRejected('Запис спостереження відхилено')
        if any(body.get(key) not in (None, False, '') for key in REJECTED_BODY):
            raise MissionRejected('Спостереження не змінює блокування')
        mission_id = self.mission.backend.mission_id
        if body.get('mission_id') != mission_id or not mission_id:
            raise MissionRejected('Спостереження не для цієї місії')
        checkpoint = body.get('checkpoint')
        position = body.get('position')
        if not isinstance(checkpoint, str) or not checkpoint.strip():
            raise MissionRejected('Потрібна контрольна точка')
        if position not in POSITIONS:
            raise MissionRejected('Потрібне спостережуване положення')
        if type(body.get('left')) is not bool or type(body.get('right')) is not bool:
            raise MissionRejected('Потрібні ліве і праве гальмо')
        note = body.get('fault_note') or ''
        if not isinstance(note, str):
            raise MissionRejected('Примітка відхилена')
        self._observation = {
            'mission_id': mission_id,
            'checkpoint': checkpoint.strip()[:80],
            'observed_at': self.clock(),
            'left': 'підтверджено' if body['left'] else 'не підтверджено',
            'right': 'підтверджено' if body['right'] else 'не підтверджено',
            'position': position,
            'fault_note': note.strip()[:160],
            'signature': self._signature(),
        }
        report = self.mission.note_operator_observation('operator inspection recorded')
        if report.get('physical') != 'UNKNOWN' or report.get('operator_observation_is_feedback') is not False:
            self._observation = None
            raise MissionRejected('Спостереження не є фізичним feedback')
        return self.view()

    def view(self):
        self._poll_at = self.clock()
        status = self.mission.backend.status()
        brake = self.mission.brake_report(self.mission._stationary_result())
        reached = status.get('reached') or []
        target = 2.0 in reached and status.get('state') == 'running'
        pwm = brake['pwm_reported']
        pwm_both = (
            pwm.get('state') == 'FRESH'
            and pwm.get('servo5_raw_us') is not None
            and pwm.get('servo6_raw_us') is not None
        )
        observation = self._observation
        current = observation is not None and observation['signature'] == self._signature()
        linked = self._link
        fresh = self._fresh()
        phase = _phase(status)
        if self._confirm and status.get('state') == 'prepared':
            phase = 'Підтвердьте запуск'
        start_allowed = (
            linked and fresh and not self._revoked and not self._reconnect_block
            and not _latched(self.mission.owner)
            and status.get('state') == 'prepared'
        )
        text = {
            'task': 'HOME → TARGET 2 м → HOME',
            'motion': 'Вперед і назад без розвороту корпусу',
            'phase': phase,
            'ready': 'Готовий до запуску' if start_allowed else 'Не готовий',
            'start_block': 'Реальний запуск заблоковано',
            'optical': 'Оптична навігація: швидкість невідома' if status.get('speed_state') == 'UNKNOWN' else 'Оптична навігація: кандидат є, production не підтверджено',
            'connection': 'Зв’язок є' if linked else 'Зв’язок втрачено',
            'owner': 'Owner: доступний' if linked else 'Owner: недоступний',
            'brakes': 'Фізичний стан гальм: UNKNOWN',
            'result': 'Завершення завдання не підтверджено',
            'target_point': 'Цільову точку досягнуто' if target else 'Цільову точку не досягнуто',
            'stop_request': 'Запит зупинки надіслано' if self._stop_sent else 'Запит зупинки: немає',
            'optical_still': 'Оптичний доказ нерухомості: є' if status.get('stop_confirmed') is True else 'Оптичний доказ нерухомості: немає',
            'apply_request': 'Запит APPLY' if brake.get('command_requested') == 'APPLY' else 'Запит APPLY: немає',
            'pwm_both': 'PWM обох виходів отримано' if pwm_both else 'PWM обох виходів: немає',
            'brake_physical': 'Фізичний стан гальм: UNKNOWN',
            'operator_wait': '' if current else 'Очікування огляду оператором',
            'operator_recorded': 'Операторський огляд зафіксовано' if current else 'Операторський огляд не актуальний' if observation else 'Операторський огляд не зафіксовано',
            'return_blocked': 'Повернення заблоковано',
            'completion': 'Завершення завдання не підтверджено',
            'scenario_a': 'A. CONTROLLED TEST: HOME → TARGET 2 м. Підготовлено до окремого приймання. Фізичний запуск заблоковано.',
            'scenario_b': 'B. OPERATOR-ASSISTED: TARGET → HOME. BLOCKED. Зміну напрямку не прийнято.',
            'scenario_c': 'C. FULLY AUTONOMOUS: HOME → TARGET → HOME. BLOCKED. Немає автоматичного підтвердження гальм.',
            'mission_id': status.get('mission_id') or '',
            'checkpoint': observation['checkpoint'] if current else '',
            'observed_at': observation['observed_at'] if current else None,
            'left_brake': observation['left'] if current else '',
            'right_brake': observation['right'] if current else '',
            'observed_position': observation['position'] if current else '',
            'fault_note': observation['fault_note'] if current else '',
            'session_valid': 'Сеанс Owner/FC: чинний' if current else 'Сеанс Owner/FC: нечинний',
            'stop_delivery': 'Доставка STOP не підтверджена' if self._stop_sent else '',
            'still': 'Нерухомість не є фізичною зупинкою',
            'stop_tablet': 'STOP доступний' if linked and not self._stop_sent else 'STOP з планшета недоступний',
            'start_label': 'ПІДТВЕРДИТИ ЗАПУСК' if self._confirm else 'START',
            'start_allowed': start_allowed,
            'stop_allowed': linked and not self._stop_sent,
            'confirm_token': self._confirm[0] if self._confirm else '',
            'real_launch': False,
            'auto_resume': False,
            'live_mission': 'LIVE MISSION: BLOCKED',
            'power1': 'POWER1: PENDING',
            'hardware_acceptance': 'Hardware acceptance: PENDING',
            'acceptance_route': FORWARD_ACCEPTANCE['route'],
        }
        if not fresh and linked:
            text['connection'] = 'Дані застарілі'
            text['start_allowed'] = False
            text['ready'] = 'Не готовий'
        return text

    def _signature(self):
        brake = self.mission.brake_report(self.mission._stationary_result())
        pwm = brake['pwm_reported']
        return (
            self.mission.backend.mission_id,
            brake.get('command_requested'),
            brake.get('command_dispatched'),
            pwm.get('state'),
            pwm.get('servo5_raw_us'),
            pwm.get('servo6_raw_us'),
            self._link,
            self.mission.velocity.session_id,
        )

    def _fresh(self):
        return self._poll_at is not None and 0.0 <= self.clock() - self._poll_at <= STALE_S

    def _require_link(self):
        if not self._link:
            raise MissionRejected('Зв’язок втрачено')

    def _require_ready(self):
        self._require_link()
        if not self._fresh():
            raise MissionRejected('Дані застарілі')


class RemoteMissionDesk:
    """Read the existing Owner runtime through the command IPC. No second Owner."""

    def __init__(self, client):
        if client is None or not hasattr(client, 'call'):
            raise MissionRejected('Owner IPC client is required')
        self.client = client
        self.runtime = None

    def view(self):
        import uuid
        actor = getattr(g, 'user', None)
        if not isinstance(actor, dict) or type(actor.get('id')) is not int:
            raise MissionRejected('Потрібен вхід.')
        try:
            reply = self.client.call('MISSION_STATUS', actor, str(uuid.uuid4()), payload={})
        except (OSError, ValueError, RuntimeError) as exc:
            raise MissionRejected('Owner IPC недоступний') from exc
        if type(reply) is not dict or reply.get('ok') is not True or type(reply.get('command')) is not dict:
            raise MissionRejected('Owner IPC не підтвердив runtime')
        command = reply['command']
        if command.get('runtime') != 'owner' or command.get('closed') is not False:
            raise MissionRejected('Owner runtime не підтверджено')
        return {
            'phase': 'Не готовий',
            'ready': 'Не готовий',
            'start_allowed': False,
            'start_block': 'Реальний запуск заблоковано',
            'real_launch': False,
            'auto_resume': False,
            'live_mission': 'LIVE MISSION: BLOCKED',
            'mission_id': command.get('mission_id') or '',
            'owner': 'Owner: доступний',
            'connection': 'Зв’язок є',
            'runtime': command.get('runtime'),
            'generation': command.get('generation'),
            'state': command.get('state'),
            'physical_stop': command.get('physical_stop') or 'UNKNOWN',
            'brake_physical': 'Фізичний стан гальм: UNKNOWN',
        }

    def prepare(self):
        raise MissionRejected('Реальний запуск заблоковано')

    def confirm(self):
        raise MissionRejected('Реальний запуск заблоковано')

    def start(self, _token):
        raise MissionRejected('Реальний запуск заблоковано')

    def cancel(self):
        raise MissionRejected('Реальний запуск заблоковано')

    def stop(self):
        raise MissionRejected('STOP з цього каналу не підтверджено')

    def observe(self, _body):
        raise MissionRejected('Спостереження не змінює блокування')

    def select_scenario(self, _name):
        return self.view()


def register(app: Flask, desk: MissionHmi):
    """Attach mission routes to the existing HMI app. No new server."""

    @app.before_request
    def mission_guard():
        if not request.path.startswith('/api/mission'):
            return None
        session = getattr(g, 'session', None)
        if not isinstance(session, dict) or not session.get('user_id'):
            return jsonify(error='Потрібен вхід.'), 401
        if request.method in ('GET', 'HEAD', 'OPTIONS'):
            return None
        token = request.headers.get('X-CSRF-Token') or ''
        expected = session.get('csrf') or ''
        if not isinstance(token, str) or not isinstance(expected, str) or not token or not hmac.compare_digest(token, expected):
            return jsonify(error='Запит відхилено. Оновіть сторінку.'), 403
        return None

    def respond(fn):
        try:
            return jsonify(fn())
        except (MissionRejected, BackendRejected) as exc:
            return jsonify(error=str(exc), **desk.view()), 409

    @app.get('/api/mission/status')
    def mission_status():
        return jsonify(desk.view())

    @app.post('/api/mission/prepare')
    def mission_prepare():
        body = request.get_json(silent=True) or {}

        def run():
            _reject_hardware(body)
            return desk.prepare()

        return respond(run)

    @app.post('/api/mission/confirm')
    def mission_confirm():
        body = request.get_json(silent=True) or {}

        def run():
            _reject_hardware(body)
            return desk.confirm()

        return respond(run)

    @app.post('/api/mission/start')
    def mission_start():
        body = request.get_json(silent=True) or {}

        def run():
            _reject_hardware(body)
            return desk.start(body.get('confirm_token'))

        return respond(run)

    @app.post('/api/mission/cancel')
    def mission_cancel():
        return respond(desk.cancel)

    @app.post('/api/mission/stop')
    def mission_stop():
        return respond(desk.stop)

    @app.post('/api/mission/observation')
    def mission_observation():
        body = request.get_json(silent=True) or {}
        return respond(lambda: desk.observe(body))

    @app.post('/api/mission/scenario')
    def mission_scenario():
        body = request.get_json(silent=True) or {}
        return respond(lambda: desk.select_scenario(body.get('scenario')))


def _reject_hardware(body):
    if isinstance(body, dict) and any(body.get(key) not in (None, False, '') for key in REJECTED_BODY):
        raise MissionRejected('Physical mission blocked')


def _latched(owner):
    try:
        return bool(owner.stop_latch)
    except (AttributeError, TypeError):
        return True


def _phase(status):
    state = status.get('state')
    if state == 'fault':
        return 'Несправність'
    if state == 'aborted':
        return 'Завдання перервано'
    if state == 'prepared':
        return 'Готовий до запуску'
    if state == 'running' and status.get('reason') == 'REVERSE_BLOCKED_PENDING_ACCEPTANCE':
        return 'Очікування зупинки'
    if state == 'running':
        return 'Рух до TARGET'
    if state == 'completed':
        return 'Завершення завдання не підтверджено'
    return 'Не готовий'
