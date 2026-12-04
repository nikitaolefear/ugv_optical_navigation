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
    if not isinstance(data, dict):
        return False
    # Explicit bridge flag wins when present; PWM alone is not physical proof.
    if data.get('telemetry_fresh') is False or data.get('heartbeat_fresh') is False:
        return False
    if data.get('telemetry_fresh') is True or data.get('heartbeat_fresh') is True:
        return True
    pwm = data.get('pwm')
    return (isinstance(pwm, (list, tuple)) and len(pwm) == 2
            and all(type(value) is int and not isinstance(value, bool) for value in pwm))


def should_drop_grant(data, *, http_reached):
    """KEEP must die when the control path is untrusted. Never auto-RELEASE."""
    if not http_reached or not isinstance(data, dict):
        return True
    return not owner_available(data)


def accept_poll(*, poll_id, latest_id):
    """Ignore out-of-order status bodies from a previous control session."""
    return poll_id == latest_id


def session_serial(data):
    if not isinstance(data, dict):
        return None
    for key in ('control_session', 'heartbeat_safety_serial', 'ready_epoch'):
        if key in data and data[key] is not None:
            return data[key]
    return None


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
    """Brake *command* telemetry — never a claim of physical clamp state."""
    if command == 'APPLY':
        return 'APPLY (команда)'
    if command == 'RELEASE':
        return 'RELEASE (команда)'
    return 'НЕВІДОМО'


def physical_brake_label(data):
    if isinstance(data, dict) and data.get('physical_brake_feedback') in ('APPLIED', 'RELEASED'):
        return f"Фізичний стан гальм: {data['physical_brake_feedback']}"
    return 'Фізичний стан гальм: UNKNOWN'


def gateway_label(*, http_reached):
    return 'WEB gateway: ONLINE' if http_reached else 'WEB gateway: OFFLINE'


def pi_label(*, http_reached, data):
    """HMI alone cannot prove Pi OFFLINE vs nginx/Wi-Fi loss without extra evidence."""
    if isinstance(data, dict) and data.get('pi_reachable') is True:
        return 'Raspberry Pi: ONLINE'
    if isinstance(data, dict) and data.get('pi_reachable') is False:
        return 'Raspberry Pi: OFFLINE'
    if http_reached:
        return 'Raspberry Pi: ONLINE (через gateway)'
    return 'Raspberry Pi: UNKNOWN'


def owner_state_label(*, http_reached, data):
    if not http_reached:
        return 'Owner: UNKNOWN'
    if not isinstance(data, dict):
        return 'Owner: UNKNOWN'
    if data.get('owner_available') is False:
        return 'Owner: INACTIVE'
    mode = data.get('service_mode')
    if mode in (None, 'UNKNOWN', 'UNAVAILABLE'):
        return 'Owner: UNKNOWN'
    if mode == 'INACTIVE':
        return 'Owner: INACTIVE'
    if owner_available(data):
        return 'Owner: ACTIVE'
    return 'Owner: INACTIVE'


def pixhawk_state_label(*, http_reached, data):
    text = pixhawk_label(http_reached=http_reached, data=data)
    if text == 'Pixhawk: недоступний':
        return 'Pixhawk: DISCONNECTED'
    if text == 'Pixhawk: доступний':
        return 'Pixhawk: CONNECTED'
    return 'Pixhawk: UNKNOWN'


def heartbeat_label(*, http_reached, data):
    if not http_reached or not isinstance(data, dict):
        return 'Heartbeat: UNKNOWN'
    if data.get('heartbeat_fresh') is False or data.get('telemetry_fresh') is False:
        return 'Heartbeat: STALE'
    if data.get('heartbeat_fresh') is True:
        return 'Heartbeat: FRESH'
    if telemetry_fresh(data):
        return 'Heartbeat: FRESH'
    return 'Heartbeat: STALE'


def flight_mode_label(data):
    if not isinstance(data, dict):
        return 'FC mode: UNKNOWN'
    mode = data.get('flight_mode') or data.get('custom_mode_name')
    if isinstance(mode, dict):
        mode = mode.get('value') or mode.get('name')
    if mode in (4, '4', 'HOLD', 'Mode(HOLD)'):
        return 'FC mode: HOLD'
    if mode in (0, '0', 'MANUAL', 'Mode(MANUAL)'):
        return 'FC mode: MANUAL'
    if mode in (None, '', 'UNKNOWN'):
        return 'FC mode: UNKNOWN'
    return f'FC mode: {mode}'


def arm_label(data):
    if not isinstance(data, dict):
        return 'ARM: UNKNOWN'
    armed = data.get('armed') or data.get('arm_state')
    if isinstance(armed, dict):
        value = armed.get('value')
        state = armed.get('state')
        if state not in (None, 'FRESH'):
            return 'ARM: UNKNOWN'
        armed = value
    if armed in (True, 'ARMED', 'ARM'):
        return 'ARM: ARM'
    if armed in (False, 'DISARMED', 'DISARM'):
        return 'ARM: DISARM'
    return 'ARM: UNKNOWN'


def stop_latch_label(data):
    if not isinstance(data, dict) or 'stop_latch' not in data:
        return 'STOP latch: UNKNOWN'
    return 'STOP latch: ACTIVE' if data.get('stop_latch') else 'STOP latch: CLEAR'


def inhibit_label(data):
    if not isinstance(data, dict) or 'inhibit_active' not in data:
        if isinstance(data, dict) and data.get('release_blocker') == 'BRAKE_RELEASE_INHIBITED':
            return 'Inhibit: ACTIVE'
        return 'Inhibit: UNKNOWN'
    return 'Inhibit: ACTIVE' if data.get('inhibit_active') else 'Inhibit: CLEAR'


def release_blocked_detail(data):
    code = release_blocker(data)
    if code is None:
        return 'RELEASE: allowed (server still authoritative)'
    return f'RELEASE blocked: {code}'


# Sigma Tab A1035 Basic, the smallest screen in the A1035 line.
TABLET_VIEWPORTS = ((1280, 800), (800, 1280), (1920, 1200))
MIN_BUTTON_PX = 72
