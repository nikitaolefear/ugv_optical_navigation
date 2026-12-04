#!/usr/bin/env python3
"""Read-only HOLD / USB stability recorder for DAY 31 control windows.

Collects samples from:
  - Owner loopback HTTP API (via SSH remote curl) — no second serial
  - Pi boot id, Owner PID, vcgencmd get_throttled
  - recent kernel USB/over-current lines

Writes JSONL primarily to a Windows/local path. Does not send MAVLink,
SET_MODE, RELEASE, ARM, or open /dev/ttyACM*.

Do NOT start a long control run until hardware is fixed and an operator
permit is granted. Default --duration-s is 0 (single sample / dry prep).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


REMOTE_SCRIPT = r"""
set -e
boot=$(cat /proc/sys/kernel/random/boot_id)
pid=$(systemctl show ugv-hmi.service -p MainPID --value 2>/dev/null || echo 0)
throttled=$(vcgencmd get_throttled 2>/dev/null || echo unavailable)
inhibit=$(stat -c '%a %U:%G' /run/ugv-disarm-policy/inhibit 2>/dev/null || echo missing)
usb=$(lsusb 2>/dev/null | tr '\n' '|' || true)
acm=$(ls -1 /dev/ttyACM* 2>/dev/null | tr '\n' '|' || true)
dmesg_tail=$(dmesg -T 2>/dev/null | grep -E -i 'over-current|usb .*disconnect|Pixhawk|ttyACM' | tail -n 12 | sed 's/"/\\"/g' | tr '\n' '`')
state=$(curl -sS --max-time 2 http://127.0.0.1:8084/api/state || echo {})
diag=$(curl -sS --max-time 2 http://127.0.0.1:8084/api/owner-diagnostics || echo {})
stop=$(curl -sS --max-time 2 http://127.0.0.1:8084/api/production-stop || echo {})
nav=$(curl -sS --max-time 2 http://127.0.0.1:8084/api/externalnav || echo {})
printf '%s\n' "$boot"
printf '%s\n' "$pid"
printf '%s\n' "$throttled"
printf '%s\n' "$inhibit"
printf '%s\n' "$usb"
printf '%s\n' "$acm"
printf '%s\n' "$dmesg_tail"
printf '%s\n' "$state"
printf '%s\n' "$diag"
printf '%s\n' "$stop"
printf '%s\n' "$nav"
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')[:-3] + 'Z'


def ssh_capture(host: str, identity: str | None) -> dict:
    cmd = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5']
    if identity:
        cmd.extend(['-i', identity])
    cmd.extend([host, 'sh', '-s'])
    # Send LF-only bytes: Windows text-mode pipes re-inject CR and break `sh -s`.
    script = REMOTE_SCRIPT.replace('\r\n', '\n').replace('\r', '\n').encode('utf-8')
    completed = subprocess.run(cmd, input=script, capture_output=True)
    stdout = completed.stdout.decode('utf-8', errors='replace')
    stderr = completed.stderr.decode('utf-8', errors='replace')
    if completed.returncode != 0:
        return {
            'ok': False,
            'error': stderr.strip() or f'ssh exit {completed.returncode}',
            'utc': utc_now(),
        }
    lines = stdout.splitlines()
    while len(lines) < 11:
        lines.append('')
    boot, pid, throttled, inhibit, usb, acm, dmesg_tail = lines[:7]
    state = _json(lines[7])
    diag = _json(lines[8])
    stop = _json(lines[9])
    nav = _json(lines[10])
    pwm = diag.get('brake_pwm') or {}
    hb = diag.get('heartbeat') or {}
    attitude = diag.get('attitude') or {}
    fc_boot = hb.get('time_boot_ms')
    if fc_boot is None:
        fc_boot = attitude.get('time_boot_ms')
    return {
        'ok': True,
        'utc': utc_now(),
        'pi_boot_id': boot.strip(),
        'owner_pid': _int(pid),
        'pi_throttled': throttled.strip(),
        'inhibit': inhibit.strip(),
        'usb_lsusb': usb.strip(),
        'tty_acm': acm.strip(),
        'kernel_usb_tail': dmesg_tail.strip(),
        'fc_time_boot_ms': fc_boot,
        'heartbeat_age_s': state.get('heartbeat_age_s'),
        'pixhawk_mode': state.get('pixhawk_mode'),
        'pixhawk_disarmed': state.get('pixhawk_disarmed'),
        'servo5_raw_us': pwm.get('servo5_raw_us'),
        'servo6_raw_us': pwm.get('servo6_raw_us'),
        'servo_state': pwm.get('servo_state'),
        'stop_latch': stop.get('stop_latch'),
        'movement_allowed': stop.get('movement_allowed'),
        'brake_release': stop.get('brake_release'),
        'reset_available': stop.get('reset_available'),
        'tx_enabled': nav.get('tx_enabled'),
        'sent': nav.get('sent'),
    }


def _json(text: str):
    try:
        return json.loads(text or '{}')
    except json.JSONDecodeError:
        return {'error': 'invalid-json', 'raw': text[:200]}


def _int(text: str):
    try:
        return int(str(text).strip())
    except (TypeError, ValueError):
        return None


def detect_events(prev: dict | None, cur: dict) -> list[str]:
    if not cur.get('ok'):
        return ['telemetry_loss_or_ssh_failure']
    events: list[str] = []
    if prev is None or not prev.get('ok'):
        return events
    if cur.get('pi_boot_id') and prev.get('pi_boot_id') and cur['pi_boot_id'] != prev['pi_boot_id']:
        events.append('raspberry_pi_reboot')
    if (cur.get('fc_time_boot_ms') is not None and prev.get('fc_time_boot_ms') is not None
            and cur['fc_time_boot_ms'] < prev['fc_time_boot_ms']):
        events.append('pixhawk_reboot_suspected')
    if cur.get('pixhawk_mode') != prev.get('pixhawk_mode'):
        events.append('mode_change')
    if 'over-current' in (cur.get('kernel_usb_tail') or '').lower() and \
            'over-current' not in (prev.get('kernel_usb_tail') or '').lower():
        events.append('usb_over_current')
    if (cur.get('tty_acm') or '') != (prev.get('tty_acm') or ''):
        events.append('usb_reconnect_or_tty_change')
    if 'disconnect' in (cur.get('kernel_usb_tail') or '').lower() and \
            'disconnect' not in (prev.get('kernel_usb_tail') or '').lower():
        events.append('usb_disconnect')
    age = cur.get('heartbeat_age_s')
    if isinstance(age, (int, float)) and age > 1.5:
        events.append('telemetry_stale')
    for key in ('stop_latch', 'movement_allowed', 'tx_enabled', 'brake_release', 'inhibit'):
        if cur.get(key) != prev.get(key):
            events.append(f'protection_change:{key}')
    if cur.get('owner_pid') != prev.get('owner_pid'):
        events.append('owner_pid_change')
    return events


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='ugvs2@192.168.110.60')
    parser.add_argument('--identity')
    parser.add_argument('--interval-s', type=float, default=1.0)
    parser.add_argument('--duration-s', type=float, default=0.0,
                        help='0 = single sample (prep). Use >=1800 only after permit.')
    parser.add_argument('--out', type=Path, required=True,
                        help='JSONL output path on Windows/local disk')
    parser.add_argument('--events-out', type=Path,
                        help='Optional JSONL of detected events only')
    args = parser.parse_args(argv)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.events_out:
        args.events_out.parent.mkdir(parents=True, exist_ok=True)

    end = time.monotonic() + max(0.0, args.duration_s)
    prev = None
    samples = 0
    with args.out.open('a', encoding='utf-8') as sink:
        events_sink = args.events_out.open('a', encoding='utf-8') if args.events_out else None
        try:
            while True:
                cur = ssh_capture(args.host, args.identity)
                events = detect_events(prev, cur)
                cur['events'] = events
                sink.write(json.dumps(cur, sort_keys=True) + '\n')
                sink.flush()
                if events and events_sink:
                    events_sink.write(json.dumps(
                        {'utc': cur.get('utc'), 'events': events, 'sample': cur},
                        sort_keys=True) + '\n')
                    events_sink.flush()
                samples += 1
                prev = cur
                if args.duration_s <= 0 or time.monotonic() >= end:
                    break
                time.sleep(max(0.2, args.interval_s))
        finally:
            if events_sink:
                events_sink.close()
    print(json.dumps({'samples': samples, 'out': str(args.out), 'events_out': str(args.events_out)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
