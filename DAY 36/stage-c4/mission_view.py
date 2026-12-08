"""Operator text for the mission panel. The server state is the only source."""
from __future__ import annotations

TASK = 'HOME → TARGET 2 м → HOME'
MOTION = 'Вперед і назад без розвороту корпусу'

PHASE_NOT_READY = 'Не готовий'
PHASE_READY = 'Готовий до запуску'
PHASE_CONFIRM = 'Підтвердьте запуск'
PHASE_TO_TARGET = 'Рух до TARGET'
PHASE_WAIT = 'Очікування зупинки'
PHASE_RETURN = 'Повернення до HOME'
PHASE_DONE = 'Завдання завершено'
PHASE_ABORTED = 'Завдання перервано'
PHASE_FAULT = 'Несправність'

# Fields the tablet may render. Coordinates, duty, markers and raw FC data are absent.
OPERATOR_FIELDS = (
    'task', 'motion', 'phase', 'ready', 'start_block', 'optical', 'connection',
    'owner', 'brakes', 'result', 'reverse_text', 'route_complete', 'live_mission',
    'power1', 'hardware_acceptance', 'stop_request', 'stop_delivery', 'still',
    'stop_tablet', 'start_label', 'start_allowed', 'stop_allowed', 'confirm_token',
    'real_launch', 'auto_resume',
)


def phase_label(status: dict, *, confirm_pending: bool) -> str:
    state = status.get('state')
    if state == 'fault':
        return PHASE_FAULT
    if state == 'aborted':
        return PHASE_ABORTED
    if state == 'completed' and status.get('reached') == [0.0, 2.0, 0.0]:
        return PHASE_DONE
    if state == 'inactive':
        return PHASE_NOT_READY
    if state == 'prepared':
        return PHASE_CONFIRM if confirm_pending else PHASE_READY
    if state == 'admitted':
        return PHASE_CONFIRM
    if state != 'running':
        return PHASE_NOT_READY
    reached = status.get('reached') or []
    if (status.get('reason') == 'REVERSE_BLOCKED_PENDING_ACCEPTANCE'
            or (2.0 in reached and reached != [0.0, 2.0, 0.0] and not status.get('reverse_admitted'))):
        return PHASE_WAIT
    note = status.get('note')
    reason = status.get('reason')
    if note in ('WAIT_STOP_BEFORE_REVERSAL', 'HOME_APPLY_REQUESTED', 'BRAKE_UNCONFIRMED'):
        return PHASE_WAIT
    if reason in ('WAIT_BRAKE_CONFIRMATION', 'WAIT_STOP_CONFIRMATION'):
        return PHASE_WAIT
    if status.get('reverse_admitted') is True:
        return PHASE_RETURN
    return PHASE_TO_TARGET


def operator_view(status: dict, facts: dict) -> dict:
    """facts are link and admission flags. No pose numbers are copied through."""
    confirm_pending = bool(facts.get('confirm_pending'))
    label = phase_label(status, confirm_pending=confirm_pending)
    linked = facts.get('link_up') is True and facts.get('owner_up') is True and facts.get('telemetry_fresh') is True
    reverse_blocked = status.get('reason') == 'REVERSE_BLOCKED_PENDING_ACCEPTANCE'
    done = label == PHASE_DONE
    brakes = 'Стан гальм підтверджено' if status.get('brake_state') == 'APPLIED' else 'Стан гальм: UNKNOWN'
    if status.get('speed_state') == 'UNKNOWN':
        optical = 'Оптична навігація: швидкість невідома'
    elif facts.get('optical_fresh') is True:
        optical = 'Оптична навігація: поза свіжа'
    elif facts.get('optical_fresh') is False:
        optical = 'Оптична навігація: поза недоступна'
    else:
        optical = 'Оптична навігація: не підтверджено'
    stop_sent = facts.get('stop_sent') is True
    view = {
        'task': TASK,
        'motion': MOTION,
        'phase': label,
        'ready': 'Готовий' if label == PHASE_READY else 'Не готовий',
        'start_block': facts.get('start_block') or '',
        'optical': optical,
        'connection': 'Зв’язок є' if facts.get('link_up') is True else 'Зв’язок втрачено',
        'owner': 'Owner: доступний' if facts.get('owner_up') is True else 'Owner: недоступний',
        'brakes': brakes,
        'result': label if label in (PHASE_DONE, PHASE_ABORTED, PHASE_FAULT) else 'Результат ще немає',
        'reverse_text': (
            'Повернення заблоковане: зміну напрямку ще не прийнято. Повний маршрут не виконано.'
            if reverse_blocked else ''
        ),
        'route_complete': done and not reverse_blocked,
        'live_mission': 'LIVE MISSION: BLOCKED',
        'power1': 'POWER1: PENDING',
        'hardware_acceptance': 'Hardware acceptance: PENDING',
        'stop_request': 'Запит STOP надіслано' if stop_sent else '',
        'stop_delivery': 'Доставка STOP не підтверджена' if stop_sent else '',
        'still': 'Нерухомість підтверджено' if status.get('stop_confirmed') is True else 'Нерухомість не підтверджено',
        'stop_tablet': 'STOP доступний' if linked and facts.get('stop_sent') is not True else 'STOP з планшета недоступний',
        'start_label': 'ПІДТВЕРДИТИ ЗАПУСК' if confirm_pending else 'START',
        'start_allowed': bool(facts.get('start_allowed')),
        'stop_allowed': linked and facts.get('stop_sent') is not True and label not in (PHASE_DONE, PHASE_ABORTED, PHASE_FAULT),
        'confirm_token': facts.get('confirm_token') or '',
        'real_launch': False,
        'auto_resume': False,
    }
    if not facts.get('telemetry_fresh', True) and facts.get('link_up') is True:
        view['connection'] = 'Дані застарілі'
        view['start_allowed'] = False
    return {key: view[key] for key in OPERATOR_FIELDS}
