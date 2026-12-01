"""Tablet decisions for WEB MANUAL. The server remains the authority.

A page reload does not send RELEASE. KEEP starts only after an explicit 202.
APPLY is not gated by the GO banner or by the RELEASE blocker.
"""

DIRECT_TABLET = frozenset({'WEB', 'WEB_MANUAL'})


def release_blocker(data):
    if not isinstance(data, dict):
        return 'BRAKE_STATUS_UNAVAILABLE'
    if data.get('service_mode') == 'WEB_MANUAL' and data.get('test_phase'):
        return data.get('release_blocker') or 'BRAKE_DIAGNOSTIC_ARMED'
    return data.get('release_blocker')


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
