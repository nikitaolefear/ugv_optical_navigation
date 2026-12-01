"""Tablet decisions for WEB MANUAL. The server remains the authority.

A page reload does not send RELEASE. KEEP starts only after an explicit 202.
APPLY is not gated by the GO banner or by the RELEASE blocker.
"""

DIRECT_TABLET = frozenset({'WEB', 'WEB_MANUAL'})


OWNER_DOWN = frozenset({
    'BRAKE_CONTROL_UNAVAILABLE', 'BRAKE_SERVICE_REQUIRED',
    'BRAKE_STORAGE_FAULT', 'BENCH_OWNER_LOST',
})
PIXHAWK_DOWN = frozenset({
    'BRAKE_OWNER_LINK_UNAVAILABLE', 'BENCH_HEARTBEAT_LOST',
    'BRAKE_HEARTBEAT_UNAVAILABLE',
})
OWNER_MODES = frozenset({'WEB_MANUAL', 'WEB', 'WEB_CH8', 'CH8', 'INACTIVE'})


def owner_available(data):
    if not isinstance(data, dict) or data.get('owner_available') is False:
        return False
    blocker = data.get('release_blocker') or data.get('apply_blocker')
    mode = data.get('service_mode')
    if mode in (None, 'UNKNOWN', 'UNAVAILABLE') or blocker in OWNER_DOWN:
        return False
    return mode in OWNER_MODES


def telemetry_fresh(data):
    pwm = data.get('pwm') if isinstance(data, dict) else None
    return (isinstance(pwm, (list, tuple)) and len(pwm) == 2
            and all(type(value) is int and not isinstance(value, bool) for value in pwm))


def release_blocker(data):
    if not isinstance(data, dict):
        return 'BRAKE_STATUS_UNAVAILABLE'
    if not owner_available(data):
        return data.get('release_blocker') or data.get('apply_blocker') or 'BRAKE_CONTROL_UNAVAILABLE'
    if data.get('service_mode') == 'WEB_MANUAL' and data.get('test_phase'):
        return data.get('release_blocker') or 'BRAKE_DIAGNOSTIC_ARMED'
    if data.get('release_blocker') is not None:
        return data.get('release_blocker')
    if not telemetry_fresh(data):
        return 'TELEMETRY_STALE'
    return None


def apply_blocked(data):
    if not isinstance(data, dict):
        return True
    return data.get('apply_available') is not True


def needs_ch8_confirm(mode):
    return mode not in DIRECT_TABLET


def start_keep(*, action, mode, state, hidden):
    """True only for an explicit tablet RELEASE that Owner just accepted."""
    return (action == 'release' and state == 'REQUESTED' and not hidden
            and mode in DIRECT_TABLET)


def reload_sends_release():
    return False


def reconnect_sends_release():
    return False


def session_loss_clears_keep():
    return True


BUTTON_LABELS = {
    'apply': 'ЗАТИСНУТИ · APPLY',
    'release': 'ВІДПУСТИТИ · RELEASE',
}


def server_label(*, http_reached):
    return 'Сервер: є' if http_reached else 'Сервер: немає'


def owner_label(*, http_reached, data):
    if not http_reached:
        return 'Owner: невідомо'
    return 'Owner: доступний' if owner_available(data) else 'Owner: недоступний'


def pixhawk_label(*, http_reached, data):
    if not http_reached or not isinstance(data, dict) or not owner_available(data):
        return 'Pixhawk: не підтверджено'
    if data.get('pixhawk_available') is True:
        return 'Pixhawk: доступний'
    if data.get('pixhawk_available') is False:
        return 'Pixhawk: недоступний'
    blocker = data.get('release_blocker') or data.get('apply_blocker')
    if blocker in PIXHAWK_DOWN:
        return 'Pixhawk: недоступний'
    return 'Pixhawk: не підтверджено'


def telemetry_label(*, http_reached, data):
    if not http_reached or not isinstance(data, dict):
        return 'Телеметрія: немає'
    return 'Телеметрія: свіжа' if telemetry_fresh(data) else 'Телеметрія: застаріла або відсутня'


def motion_label(data):
    if not isinstance(data, dict) or 'movement_allowed' not in data:
        return 'Програмний дозвіл руху: не підтверджено'
    if data.get('movement_allowed') is True:
        return 'Програмний дозвіл руху: дозволено'
    return 'Програмний дозвіл руху: заборонено'


def traction_block_label(data):
    readiness = data.get('traction_readiness') if isinstance(data, dict) else None
    if isinstance(readiness, dict) and readiness.get('ready') is False:
        return 'Програмне блокування тяги: активне'
    if isinstance(data, dict) and data.get('movement_allowed') is False:
        return 'Програмне блокування тяги: активне'
    if isinstance(readiness, dict) and readiness.get('ready') is True:
        return 'Програмне блокування тяги: зняте'
    return 'Програмне блокування тяги: не підтверджено'


def isolation_label(data):
    if isinstance(data, dict) and data.get('physical_drive_interlocked') is True:
        return 'Фізична ізоляція: підтверджена'
    return 'Фізична ізоляція: не підтверджена'


def command_label(command):
    return {'APPLY': 'ЗАТИСНУТО', 'RELEASE': 'ВІДПУЩЕНО'}.get(command, 'НЕВІДОМО')


# Sigma Tab A1035 Basic, the smallest screen in the A1035 line.
TABLET_VIEWPORTS = ((1280, 800), (800, 1280))
MIN_BUTTON_PX = 72
