"""Read the Owner's loopback diagnostics and check the HOLD-only baseline."""
import argparse
import json
import math
from pathlib import Path
import subprocess
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

from start_hold_only import BOOT_ID, INHIBIT, check_inhibit, owner_command


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def checks(state, diagnostics, stop, nav, *, operator_readback=None):
    params = diagnostics.get('parameters') or {}
    apply_only = params.get('UGVB_APPLY_ONLY') or {}
    pwm = diagnostics.get('brake_pwm') or {}
    web = stop.get('web_brake') or {}
    heartbeat_age = state.get('heartbeat_age_s')
    param_age = apply_only.get('age_s')

    def age_ok(age, limit):
        return type(age) in (int, float) and math.isfinite(age) and 0 <= age <= limit

    return {
        'heartbeat_fresh': state.get('heartbeat_reason') is None and age_ok(heartbeat_age, 1.5),
        'hold_disarmed': state.get('pixhawk_mode') == 4 and state.get('pixhawk_disarmed') is True,
        'fc_apply_only': (apply_only.get('value') == 1 and age_ok(param_age, 30))
        if apply_only else operator_readback == 1,
        'pwm_apply_command': pwm.get('servo_state') == 'FRESH'
        and [pwm.get('servo5_raw_us'), pwm.get('servo6_raw_us')] == [999, 999],
        'release_blocked': web.get('mode') == 'INACTIVE'
        and web.get('release_blocker') == 'BRAKE_SERVICE_REQUIRED'
        and stop.get('stop_latch') is True and stop.get('reset_available') is False,
        'movement_blocked': stop.get('movement_allowed') is False,
        'externalnav_tx_off': nav.get('tx_enabled') is False and nav.get('sent') == 0,
        'no_active_release': stop.get('brake_release') == 'HOLD' and web.get('permit') is None,
    }


def fetch(opener, route):
    with opener.open('http://127.0.0.1:8084/api/' + route, timeout=2) as response:
        return json.load(response)


def runtime():
    unit = subprocess.check_output(
        ['systemctl', 'show', 'ugv-hmi.service', '-p', 'ActiveState', '-p', 'MainPID'], text=True)
    status = dict(line.split('=', 1) for line in unit.splitlines())
    pid = int(status['MainPID'])
    if status['ActiveState'] != 'active' or pid <= 0:
        raise ValueError('Owner is not active')
    arguments = Path(f'/proc/{pid}/cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
    uid = int(arguments[arguments.index('--web-disarm-client-uid') + 1])
    gid = int(arguments[arguments.index('--web-disarm-client-gid') + 1])
    if arguments != owner_command(uid, gid) or arguments[-1] != BOOT_ID.read_text().strip():
        raise ValueError('Owner is not running the fixed current-boot HOLD-only profile')
    check_inhibit(INHIBIT)
    return pid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--operator-apply-only-readback', type=int, choices=(1,),
                        help='Value freshly read from Pixhawk through an approved read-only path')
    args = parser.parse_args()
    try:
        pid = runtime()
        opener = build_opener(ProxyHandler({}), NoRedirect())
        state, diagnostics, stop, nav = (fetch(opener, route) for route in
                                         ('state', 'owner-diagnostics', 'production-stop', 'externalnav'))
        results = checks(state, diagnostics, stop, nav,
                         operator_readback=args.operator_apply_only_readback)
        if runtime() != pid:
            raise ValueError('Owner restarted during verification')
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as exc:
        print(json.dumps({'ready': False, 'error': str(exc)}))
        return 1
    results.update(owner_active=True, fixed_current_boot_profile=True, inhibit_present=True)
    print(json.dumps({'ready': all(results.values()), 'checks': results,
                      'operator_apply_only_readback': args.operator_apply_only_readback}, indent=2))
    return 0 if all(results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
