"""Record HOLD stability on the observer PC. The remote sample is read-only."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

USB_EVENTS = re.compile(r'over-current|USB disconnect|new .*USB device|Product: Pixhawk|ttyACM', re.I)
HOLD_MODE = 4


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def stdout(*command):
    completed = subprocess.run(command, capture_output=True, text=True, timeout=3, check=True)
    return completed.stdout.strip()


def inhibit_trusted():
    marker = Path('/run/ugv-disarm-policy/inhibit')
    parent, entry = marker.parent.lstat(), marker.lstat()
    return (stat.S_ISDIR(parent.st_mode) and stat.S_ISREG(entry.st_mode)
            and parent.st_uid == entry.st_uid == 0 and not (parent.st_mode | entry.st_mode) & 0o022)


def kernel_events():
    completed = subprocess.run(
        ['journalctl', '-k', '-b', '--since', '20 seconds ago', '-o', 'json', '--no-pager'],
        capture_output=True, text=True, timeout=3, check=True)
    if completed.stderr.strip():
        raise OSError('Kernel journal may be unavailable or incomplete')
    raw = completed.stdout
    events = []
    for line in raw.splitlines():
        if not line.startswith('{'):
            continue
        entry = json.loads(line)
        message = entry.get('MESSAGE')
        if isinstance(message, str) and USB_EVENTS.search(message):
            events.append({'cursor': entry['__CURSOR'], 'utc_us': entry['__REALTIME_TIMESTAMP'],
                           'message': message})
    return events


def sample_pi():
    row = {'utc': utc(), 'errors': {}}

    def probe(name, function):
        try:
            return function()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            row['errors'][name] = str(exc)
            return None

    row['pi_boot_id'] = probe('boot_id', lambda: Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    row['owner_pid'] = probe('owner_pid', lambda: int(stdout(
        'systemctl', 'show', 'ugv-hmi.service', '-p', 'MainPID', '--value')))
    row['inhibit'] = probe('inhibit', inhibit_trusted)
    row['undervoltage_flags'] = probe('undervoltage', lambda: int(stdout(
        'vcgencmd', 'get_throttled').split('=', 1)[1], 0))
    row['usb_events'] = probe('kernel_journal', kernel_events)
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def get(route):
        with opener.open('http://127.0.0.1:8084/api/' + route, timeout=1.5) as response:
            return json.load(response)

    state, diag, stop, nav = (probe(route, lambda: get(route)) or {} for route in
                              ('state', 'owner-diagnostics', 'production-stop', 'externalnav'))
    pwm = diag.get('brake_pwm') or {}
    rc = diag.get('rc') or {}
    web = stop.get('web_brake') or {}
    row.update(heartbeat_age_s=state.get('heartbeat_age_s'), mode=state.get('pixhawk_mode'),
               disarmed=state.get('pixhawk_disarmed'),
               fc_uptime_ms=rc.get('time_boot_ms') if pwm.get('rc_state') == 'FRESH' else None,
               servo_pwm=[pwm.get('servo5_raw_us'), pwm.get('servo6_raw_us')],
               pwm_fresh=pwm.get('servo_state') == 'FRESH',
               stop_latch=stop.get('stop_latch'), movement_allowed=stop.get('movement_allowed'),
               brake_release=stop.get('brake_release'), release_blocker=web.get('release_blocker'),
               release_permit=web.get('permit'), tx_enabled=nav.get('tx_enabled'),
               sent=nav.get('sent'))
    return row


def events_for(row, prior, seen, gap):
    events = []
    if row['usb_events'] is None:
        events.append('usb_journal_unavailable')
    for event in row['usb_events'] or []:
        if event['cursor'] not in seen:
            seen.add(event['cursor'])
            events.append('usb_overcurrent' if 'over-current' in event['message'].lower()
                          else 'usb_disconnect' if 'disconnect' in event['message'].lower()
                          else 'usb_enumeration')
    if gap > 10:
        events.append('sample_gap')
    if prior:
        if row['pi_boot_id'] != prior['pi_boot_id']:
            events.append('pi_boot_changed')
        if row['owner_pid'] != prior['owner_pid']:
            events.append('owner_pid_changed')
        current, previous = row['fc_uptime_ms'], prior['fc_uptime_ms']
        if type(current) is int and type(previous) is int and current < previous:
            events.append('fc_uptime_regressed')
        if row['mode'] is not None and row['mode'] != prior['mode']:
            events.append('mode_changed')
    age = row['heartbeat_age_s']
    if (type(age) not in (int, float) or not 0 <= age <= 1.5
            or type(row['fc_uptime_ms']) is not int or not row['pwm_fresh']
            or any(route in row['errors'] for route in (
                'state', 'owner-diagnostics', 'production-stop', 'externalnav'))):
        events.append('telemetry_invalid')
    if row['undervoltage_flags'] is not None and row['undervoltage_flags'] & 1:
        events.append('pi_undervoltage')
    if not (row['pi_boot_id'] and row['owner_pid'] and row['mode'] == HOLD_MODE
            and row['disarmed'] is True and row['inhibit'] is True
            and row['stop_latch'] is True and row['movement_allowed'] is False
            and row['tx_enabled'] is False and row['sent'] == 0
            and row['release_permit'] is None and row['brake_release'] == 'HOLD'
            and row['release_blocker'] == 'BRAKE_SERVICE_REQUIRED'
            and row['servo_pwm'] == [999, 999]):
        events.append('hold_or_protection_invalid')
    return events


def record(args):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+@[A-Za-z0-9][A-Za-z0-9_.-]*', args.target):
        raise ValueError('Expected a configured SSH user@host')
    source = Path(__file__).read_bytes()
    seen = set()
    prior = None
    last = started = time.monotonic()
    with args.output.open('x', encoding='utf-8', buffering=1) as output:
        def save(row):
            output.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')

        while True:
            try:
                run = subprocess.run(
                    ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                     '-o', 'ConnectTimeout=4', args.target, 'python3', '-', '--sample'],
                    input=source, capture_output=True, timeout=12, check=True)
                row = json.loads(run.stdout)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                save({'utc': utc(), 'events': ['ssh_or_sample_lost'], 'error': str(exc)})
                return 1
            now = time.monotonic()
            row['observer_elapsed_s'] = now - started
            row['events'] = events_for(row, prior, seen, now - last)
            save(row)
            if row['events']:
                print('FAIL:', ', '.join(row['events']))
                return 1
            if prior is None:
                started = now  # Count stability from the first verified sample.
            elif now - started >= args.seconds:
                print('PASS: read-only sample window completed')
                return 0
            prior, last = row, now
            time.sleep(args.interval)


def main():
    if sys.argv[1:] == ['--sample']:
        print(json.dumps(sample_pi(), allow_nan=False))
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('output', type=Path)
    parser.add_argument('--seconds', type=int, default=2100)
    parser.add_argument('--interval', type=float, default=2.0)
    args = parser.parse_args()
    if args.seconds < 1800 or not 0.5 <= args.interval <= 5:
        parser.error('Use at least 1800 seconds and an interval of 0.5–5 seconds')
    return record(args)


if __name__ == '__main__':
    raise SystemExit(main())
