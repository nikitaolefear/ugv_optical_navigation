#!/usr/bin/env python3
"""BENCH_READY probe for independent WEB profile — no physical RELEASE.

Reuses the Codex web-direct maintenance helpers. Opens serial only while
Owner is stopped (never a second concurrent serial). Restores HOLD-only /
APPLY-only in finally. Does not print the physical-test GO line.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

# Import helpers/state from the installed Codex cycle script without executing main.
CODEX = Path('/tmp/day30-web-direct-diagnostic-record.py')
ns: dict = {'__name__': 'day30_web_direct_helpers', '__file__': str(CODEX)}
source = CODEX.read_text(encoding='utf-8')
# Strip the flock/main block so import is side-effect free.
cut = source.find("signal.signal(signal.SIGTERM")
if cut < 0:
    raise SystemExit('Codex script layout changed; cannot load helpers')
exec(compile(source[:cut], str(CODEX), 'exec'), ns)  # noqa: S102

require = ns['require']
api = ns['api']
hold_disarmed = ns['hold_disarmed']
inhibit = ns['inhibit']
stop_owner = ns['stop_owner']
start_owner = ns['start_owner']
restore = ns['restore']
prepare = ns['prepare']
wait_owner = ns['wait_owner']
dropin = ns['dropin']
profile = ns['profile']
session_dir = ns['session_dir']
status_line = ns['status_line']
atomic = ns['atomic']
unit = ns['unit']


def snapshot():
    diagnostic = api(8084, 'owner-diagnostics')
    stop = api(8084, 'production-stop')
    sample = diagnostic.get('brake_pwm') or {}
    rc = diagnostic.get('rc') or {}
    web = stop.get('web_brake') or {}
    return {
        't': time.time(),
        'brake_release': stop.get('brake_release'),
        'brake_fault': stop.get('brake_fault'),
        'web_brake': web,
        'ready_blocker': web.get('ready_blocker'),
        'permit': web.get('permit'),
        'mode': web.get('mode'),
        'release_blocker': web.get('release_blocker'),
        'rc_age_s': rc.get('age_s'),
        'ch3': (rc.get('channels') or {}).get('3'),
        'ch8': (rc.get('channels') or {}).get('8'),
        'rc_at': rc.get('at'),
        'servo5': sample.get('servo5_raw_us'),
        'servo6': sample.get('servo6_raw_us'),
        'rc8_us': sample.get('rc8_us'),
        'rc_state': sample.get('rc_state'),
        'servo_state': sample.get('servo_state'),
        'interval_request': sample.get('interval_request'),
        'brake_rc_interval': diagnostic.get('brake_rc_interval'),
        'service_rc': diagnostic.get('service_rc'),
        'stop_latch': stop.get('stop_latch'),
        'movement_allowed': stop.get('movement_allowed'),
        'motion_permitted': stop.get('motion_permitted'),
    }


def ready_probe(observe_s: float = 25.0):
    require(inhibit.is_file() and hold_disarmed(), 'HOLD/DISARMED with inhibit required')
    # Always re-prepare so UGVB_SERVICE=2 / APPLY_ONLY=0 match WEB_ONLY.
    # A leftover original-parameters.json from a prior cycle must not skip this.
    prepare()
    conf = dropin.read_text()
    require('--brake-hold-only' in conf and '--isolated-brake-cycle' not in conf,
            'Unexpected baseline profile')
    execstart = next(line for line in conf.splitlines() if line.startswith('ExecStart=/'))
    log_path = Path('/run/ugv-day30-bench-ready-only.jsonl')
    result = {
        'reached_ready': False,
        'first_ready_at': None,
        'last_blocker': None,
        'samples': 0,
        'rc_hz_est': None,
    }
    status_line('READY_PROBE — starting VESC_ISOLATED_WEB_ONLY (no RELEASE)')
    try:
        stop_owner()
        atomic(profile, ('[Service]\nExecStart=\n' + execstart +
                         ' --isolated-brake-cycle VESC_ISOLATED_WEB_ONLY\n').encode(), 0o644)
        start_owner()
        deadline = time.monotonic() + observe_s
        rc_stamps = []
        blockers = []
        with open(log_path, 'w', encoding='utf-8') as log:
            while time.monotonic() < deadline:
                require(inhibit.is_file(), 'Inhibit missing')
                try:
                    row = snapshot()
                except (OSError, ValueError, KeyError) as exc:
                    log.write(json.dumps({'t': time.time(), 'error': str(exc)}) + '\n')
                    time.sleep(0.1)
                    continue
                result['samples'] += 1
                log.write(json.dumps(row, ensure_ascii=False) + '\n')
                if row.get('rc_at') is not None:
                    if not rc_stamps or row['rc_at'] != rc_stamps[-1]:
                        rc_stamps.append(row['rc_at'])
                        rc_stamps = rc_stamps[-20:]
                blocker = row.get('ready_blocker')
                if blocker:
                    result['last_blocker'] = blocker
                    if not blockers or blockers[-1] != blocker:
                        blockers.append(blocker)
                        print(f'blocker={blocker} phase={row.get("brake_release")} '
                              f'permit={row.get("permit")} interval={row.get("brake_rc_interval")}',
                              flush=True)
                phase = row.get('brake_release')
                permit = row.get('permit')
                if phase == 'BENCH_READY' or permit == 'BENCH_READY':
                    if not result['reached_ready']:
                        result['reached_ready'] = True
                        result['first_ready_at'] = row['t']
                        print('BENCH_READY reached; ready_blocker='
                              f'{row.get("ready_blocker")!r}; mode={row.get("mode")}', flush=True)
                    # Stay a few samples to confirm stability, then exit without RELEASE.
                    if time.time() - result['first_ready_at'] >= 2.0:
                        break
                if phase == 'BENCH_FINISHED':
                    print(f'FINISHED early fault={row.get("brake_fault")} '
                          f'last_blocker={result["last_blocker"]}', flush=True)
                    break
                # Safety: never allow motion / RELEASE PWM during this probe.
                require(row.get('movement_allowed') is False, 'movement_allowed flipped true')
                require(row.get('motion_permitted') is False, 'motion_permitted flipped true')
                if row.get('servo5') not in (None, 999) or row.get('servo6') not in (None, 999):
                    raise RuntimeError(f'Unexpected PWM during ready probe: '
                                       f'{row.get("servo5")}/{row.get("servo6")}')
                time.sleep(0.05)
        gaps = [b - a for a, b in zip(rc_stamps, rc_stamps[1:])]
        if gaps:
            mid = sorted(gaps)[len(gaps) // 2]
            result['rc_hz_est'] = round(1.0 / mid, 2) if mid > 0 else None
            result['rc_median_gap_s'] = round(mid, 4)
        result['blockers_seen'] = blockers
        result['log'] = str(log_path)
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
        if result['reached_ready']:
            status_line('READY_PASS — BENCH_READY without RELEASE')
        else:
            status_line(f'READY_BLOCKED — last={result["last_blocker"]} '
                        f'seen={blockers}')
    finally:
        restore()
        print('HOLD-only and Pixhawk APPLY-only restored', flush=True)
    return 0 if result['reached_ready'] else 2


if __name__ == '__main__':
    os.umask(0o022)
    if sys.argv[1:] == ['ready']:
        raise SystemExit(ready_probe())
    if sys.argv[1:] == ['prepare']:
        prepare()
        raise SystemExit(0)
    if sys.argv[1:] == ['restore']:
        restore()
        raise SystemExit(0)
    raise SystemExit('Expected: ready | prepare | restore')
