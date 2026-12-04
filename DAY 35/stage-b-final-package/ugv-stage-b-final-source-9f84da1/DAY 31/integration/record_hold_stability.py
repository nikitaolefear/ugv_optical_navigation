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

USB_EVENTS = {
    'usb_overcurrent': re.compile(r'over[ -]?current', re.I),
    'usb_disconnect': re.compile(r'USB disconnect|USB device.*disconnected', re.I),
    'usb_bootloader': re.compile(r'Pixhawk[^\n]*?(?:-BL\b|bootloader)', re.I),
    'usb_enumeration': re.compile(
        r'new .*USB device|Product:.*Pixhawk|ttyACM\d+.*USB ACM|reset .*USB device', re.I),
}
JOURNAL_LOSS = re.compile(r'missed \d+ kernel messages|(?:dropped|suppressed|lost) \d+ messages', re.I)
INCIDENT_GAP_US = 15_000_000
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


def kernel_journal(boot_id, anchor=None):
    command = ['journalctl', '-k', '-b', '-o', 'json', '--no-pager']
    if anchor is None:
        command += ['-n', '1']
    else:
        # Include the anchor to prove it still exists. Seeking alone can resume
        # at the next available record after rotation, silently hiding a gap.
        command += ['--cursor', anchor]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=3, check=True)
    if completed.stderr.strip():
        raise OSError('Kernel journal may be unavailable or incomplete')
    return journal_window(completed.stdout, boot_id, anchor)


def journal_window(raw, boot_id, anchor):
    entries = [json.loads(line) for line in raw.splitlines() if line.strip()]
    if not entries or (anchor is not None and entries[0].get('__CURSOR') != anchor):
        raise ValueError('Kernel journal anchor missing (rotation or access loss)')
    boot = boot_id.replace('-', '')
    prior_time = -1
    cursors = set()
    events = []
    for index, entry in enumerate(entries):
        cursor = entry['__CURSOR']
        monotonic_us = int(entry['__MONOTONIC_TIMESTAMP'])
        if (entry['_BOOT_ID'] != boot or not cursor or cursor in cursors
                or monotonic_us < prior_time):
            raise ValueError('Kernel journal boot, cursor or ordering changed')
        cursors.add(cursor)
        prior_time = monotonic_us
        message = entry['MESSAGE']
        if isinstance(message, str):
            if JOURNAL_LOSS.search(message):
                raise ValueError('Kernel journal reports dropped messages')
            if anchor is not None and index:
                event = classify_usb(message)
                if event:
                    events.append(dict(cursor=cursor, kind=event, monotonic_us=monotonic_us,
                                       utc_us=entry['__REALTIME_TIMESTAMP'], message=message))
    return dict(cursor=entries[-1]['__CURSOR'], covered=True, events=events)


def classify_usb(message):
    return next((name for name, pattern in USB_EVENTS.items() if pattern.search(message)), None)


def correlate_usb(events, incident=None):
    for event in events:
        stamp = event['monotonic_us']
        new_fault = (incident and incident['application_returned']
                     and event.get('kind') in ('usb_overcurrent', 'usb_disconnect', 'usb_bootloader'))
        if incident is None or new_fault or stamp - incident['last_monotonic_us'] > INCIDENT_GAP_US:
            incident = dict(id=event['cursor'], last_monotonic_us=stamp, application_returned=False)
        if (event.get('kind') == 'usb_enumeration'
                and re.search(r'Product:.*Pixhawk', event.get('message', ''), re.I)):
            incident['application_returned'] = True
        incident['last_monotonic_us'] = stamp
        event['incident_id'] = incident['id']
    return incident


def uptime_sources(diag):
    attitude, rc = diag.get('attitude') or {}, diag.get('rc') or {}
    candidates = {}
    for name, sample, accepted in (
            ('ATTITUDE', attitude, attitude.get('fresh') is True and attitude.get('valid') is True),
            ('RC_CHANNELS', rc, True)):
        age, uptime = sample.get('age_s'), sample.get('time_boot_ms')
        if accepted and fresh(age) and type(uptime) is int and 0 <= uptime <= 0xffffffff:
            candidates[name] = uptime
    return candidates


def fresh(age):
    return type(age) in (int, float) and 0 <= age <= 1.5


def fc_reboot(row, prior):
    if prior is None:
        return None
    current = row.get('fc_uptime_sources', {})
    previous = prior.get('fc_uptime_sources', {})
    common = current.keys() & previous.keys()
    return any(current[name] < previous[name] for name in common) if common else None


def sample_pi(anchor=None, *, preflight=False):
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
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def get(route):
        with opener.open('http://127.0.0.1:8084/api/' + route, timeout=1.5) as response:
            return json.load(response)

    state, diag, stop, nav = (probe(route, lambda: get(route)) or {} for route in
                              ('state', 'owner-diagnostics', 'production-stop', 'externalnav'))
    pwm = diag.get('brake_pwm') or {}
    uptime = uptime_sources(diag)
    params = diag.get('parameters') or {}
    def param(name):
        value = params.get(name) or {}
        return value.get('value') if fresh_parameter(value.get('age_s')) else None
    web = stop.get('web_brake') or {}
    row.update(heartbeat_age_s=state.get('heartbeat_age_s'), mode=state.get('pixhawk_mode'),
               disarmed=state.get('pixhawk_disarmed'),
               fc_uptime_sources=uptime, fc_uptime_ms=next(iter(uptime.values()), None),
               heartbeat_reason=state.get('heartbeat_reason'),
               apply_only=param('UGVB_APPLY_ONLY'), service=param('UGVB_SERVICE'),
               servo_pwm=[pwm.get('servo5_raw_us'), pwm.get('servo6_raw_us')],
               pwm_fresh=pwm.get('servo_state') == 'FRESH',
               stop_latch=stop.get('stop_latch'), movement_allowed=stop.get('movement_allowed'),
               brake_release=stop.get('brake_release'), release_blocker=web.get('release_blocker'),
               release_permit=web.get('permit'), web_mode=web.get('mode'),
               release_timers={name: web[name] for name in web if name.endswith('_remaining_s')},
               tx_enabled=nav.get('tx_enabled'),
               sent=nav.get('sent'))
    if preflight:
        row['owner_active'] = probe('owner_active', lambda: stdout(
            'systemctl', 'show', 'ugv-hmi.service', '-p', 'ActiveState', '--value') == 'active')
        owners = probe('serial_ownership', lambda: json.loads(stdout(
            'sudo', '-n', '/usr/local/libexec/ugv-pixhawk-owners')))
        row['serial_sole_owner'] = (owners.get('owners') == [row['owner_pid']]
                                    if owners and owners.get('complete') is True and row['owner_pid'] else None)
    journal = probe('kernel_journal', lambda: kernel_journal(row['pi_boot_id'], anchor)) if row['pi_boot_id'] else None
    row['journal_anchor'] = anchor
    row['journal_cursor'] = journal['cursor'] if journal else None
    row['journal_covered'] = bool(journal and journal['covered'])
    row['usb_events'] = journal['events'] if journal else None
    final_boot = probe('boot_id_after', lambda: Path('/proc/sys/kernel/random/boot_id').read_text().strip())
    if final_boot is None or final_boot != row['pi_boot_id']:
        row['journal_covered'] = False
    return row


def fresh_parameter(age):
    return type(age) in (int, float) and 0 <= age <= 30


def release_blocked(row):
    return (row.get('release_blocker') == 'BRAKE_SERVICE_REQUIRED'
            and row.get('brake_release') == 'HOLD' and row.get('web_mode') == 'INACTIVE'
            and row.get('release_permit') is None and isinstance(row.get('release_timers'), dict)
            and all(value is None for value in row['release_timers'].values()))


def events_for(row, prior, seen, gap):
    events = []
    if row['usb_events'] is None or not row['journal_covered'] or not row['journal_cursor']:
        events.append('usb_journal_unavailable')
    for event in row['usb_events'] or []:
        if event['cursor'] not in seen:
            seen.add(event['cursor'])
            events.append(event['kind'])
    if gap > 10:
        events.append('sample_gap')
    if prior:
        if row['pi_boot_id'] != prior['pi_boot_id']:
            events.append('pi_boot_changed')
        if row['owner_pid'] != prior['owner_pid']:
            events.append('owner_pid_changed')
        reboot = fc_reboot(row, prior)
        if reboot is True:
            events.append('fc_uptime_regressed')
        elif reboot is None:
            events.append('fc_uptime_continuity_unknown')
        if row['mode'] is not None and row['mode'] != prior['mode']:
            events.append('mode_changed')
    age = row['heartbeat_age_s']
    if (not fresh(age) or row['heartbeat_reason'] is not None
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
            and release_blocked(row)
            and row['servo_pwm'] == [999, 999]):
        events.append('hold_or_protection_invalid')
    return events


def baseline_token(anchor):
    if not re.fullmatch(r'[A-Za-z0-9;=:_+./-]{1,1024}', anchor or ''):
        raise ValueError('Expected a journal cursor')
    return anchor


def remote_sample(target, source, anchor=None, *, preflight=False):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+@[A-Za-z0-9][A-Za-z0-9_.-]*', target):
        raise ValueError('Expected a configured SSH user@host')
    # OpenSSH sends the remote arguments through a shell. Quote the cursor
    # because real journal cursors contain semicolons.
    import shlex
    command = ['python3', '-', '--sample-preflight' if preflight else '--sample']
    if anchor:
        command.append(baseline_token(anchor))
    run = subprocess.run(
        ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
         '-o', 'ConnectTimeout=4', target, shlex.join(command)],
        input=source, capture_output=True, timeout=12, check=True)
    return json.loads(run.stdout)


def record(args):
    source = Path(__file__).read_bytes()
    # Prepare the cursor before counting the first valid stability sample.
    anchor = None
    incident = None
    seen = set()
    prior = None
    last = started = time.monotonic()
    with args.output.open('x', encoding='utf-8', buffering=1) as output:
        def save(row):
            output.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')

        while True:
            try:
                row = remote_sample(args.target, source, anchor)
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                save({'utc': utc(), 'events': ['ssh_or_sample_lost'], 'error': str(exc)})
                return 1
            now = time.monotonic()
            row['observer_elapsed_s'] = now - started
            if row['usb_events']:
                incident = correlate_usb(row['usb_events'], incident)
            anchor = row['journal_cursor']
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
    if len(sys.argv) in (2, 3) and sys.argv[1] in ('--sample', '--sample-preflight'):
        anchor = baseline_token(sys.argv[2]) if len(sys.argv) == 3 else None
        print(json.dumps(sample_pi(anchor, preflight=sys.argv[1] == '--sample-preflight'), allow_nan=False))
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
