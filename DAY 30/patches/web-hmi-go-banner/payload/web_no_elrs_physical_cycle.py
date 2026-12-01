#!/usr/bin/env python3
"""Physical WEB cycle without ELRS requirement at GO.

Reuses Codex web-direct helpers. Does NOT send RELEASE itself — operator uses HMI.
Keeps 15 s WEB absolute release window (firmware/Owner; lease 350 ms).
Records the full active window, then 10 s after cycle completion (APPLY or expiry).
Requires explicit operator GO time; run only after separate RELEASE permission.

Timing: isolated profile starts near GO (not GO-23). setup_s is not burned while
waiting for the agreed wall-clock time. START is announced only with enough
setup_remaining_s; expired permits are never auto-extended.

Writes /run/ugv-day30-brake-test.json so HMI shows GO/СТАРТ from server phase
(RELEASE before GO is rejected by Owner).

Usage:
  sudo -n python -I web_no_elrs_physical_cycle.py prepare
  sudo -n python -I web_no_elrs_physical_cycle.py cycle START_EPOCH
  sudo -n python -I web_no_elrs_physical_cycle.py restore
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

CODEX = Path('/tmp/day30-web-direct-diagnostic-record.py')
ns: dict = {'__name__': 'day30_web_helpers', '__file__': str(CODEX)}
source = CODEX.read_text(encoding='utf-8')
cut = source.find('signal.signal(signal.SIGTERM')
if cut < 0:
    raise SystemExit('Codex helper layout changed')
exec(compile(source[:cut], str(CODEX), 'exec'), ns)  # noqa: S102

require = ns['require']
api = ns['api']
hold_disarmed = ns['hold_disarmed']
inhibit = ns['inhibit']
stop_owner = ns['stop_owner']
start_owner = ns['start_owner']
_restore = ns['restore']
prepare = ns['prepare']
dropin = ns['dropin']
profile = ns['profile']
session_dir = ns['session_dir']
status_line = ns['status_line']
atomic = ns['atomic']
state = ns['state']

# Phase helper ships beside this script and under production_stop/.
_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))
sys.path.insert(0, str(_HERE / 'production_stop'))
from brake_test_phase import (  # noqa: E402
    GO_BLOCKER, arm_test, clear_phase, heartbeat, write_phase,
)

RELEASE_WINDOW_S = 15.0
POST_RECORD_S = 10.0
READY_GRACE_S = 20.0
# Start isolated only this many seconds before GO — do not burn setup while waiting.
PROFILE_LEAD_S = 16.0
# Before СТАРТ: require enough remaining service window for operator RELEASE accept.
MIN_SETUP_REMAIN_S = 20.0


def restore():
    try:
        clear_phase()
    except OSError:
        pass
    _restore()


def _set_phase(phase, *, go_unix=None, reason=None, record_until_unix=None, test_id=None):
    try:
        write_phase(phase, go_unix=go_unix, reason=reason,
                    record_until_unix=record_until_unix, test_id=test_id)
    except (OSError, ValueError) as exc:
        status_line(f'PHASE_WRITE_FAIL — {exc}')


def cycle_no_elrs(start: int):
    require(start - time.time() >= PROFILE_LEAD_S + 5
            and (session_dir / 'original-parameters.json').is_file(),
            'Prepared cycle and a future start are required')
    require(inhibit.is_file() and hold_disarmed(), 'HOLD/DISARMED with inhibit required')
    conf = dropin.read_text()
    require('--brake-hold-only' in conf and '--isolated-brake-cycle' not in conf,
            'Unexpected baseline profile')
    execstart = next(line for line in conf.splitlines() if line.startswith('ExecStart=/'))
    status_line('SCHEDULED_NO_ELRS')
    test_id = arm_test(start)
    status_line(f'TEST_ARMED — {test_id}')
    # Wait in HOLD-only until near GO — setup_s must not run during this sleep.
    time.sleep(max(0, start - PROFILE_LEAD_S - time.time()))
    stage = 0
    apply_observed_at = None
    terminal_at = None
    apply_source = None  # 'WEB_APPLY' | 'WINDOW_EXPIRED' | None
    last_sample = None
    last_pair = None
    saw_ready = False
    announced = False
    prev_phase = None
    recording_marked = False
    aborted = False
    log_path = Path(f'/run/ugv-day30-web-no-elrs-pwm-{start}.jsonl')
    fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, 'w', buffering=1) as log:
            stop_owner()
            atomic(profile, ('[Service]\nExecStart=\n' + execstart +
                             ' --isolated-brake-cycle VESC_ISOLATED_WEB_ONLY\n').encode(), 0o644)
            start_owner()
            while True:
                now_mono = time.monotonic()
                now = time.time()
                if apply_observed_at is not None and now_mono >= apply_observed_at + POST_RECORD_S:
                    break
                if terminal_at is not None and now_mono >= terminal_at + POST_RECORD_S:
                    break
                if not announced and now >= start + READY_GRACE_S:
                    aborted = True
                    status_line('ABORTED — BENCH_READY not reached in time')
                    _set_phase('ABORTED', go_unix=start, reason='BENCH_READY_TIMEOUT', test_id=test_id)
                    break
                if (announced and terminal_at is None and apply_observed_at is None
                        and now >= start + RELEASE_WINDOW_S + 1.0):
                    # Full absolute window elapsed without a recorded clamp edge.
                    terminal_at = now_mono
                    status_line('WINDOW_END — запис ще 10 с')
                    if not recording_marked:
                        _set_phase('RECORDING', go_unix=start,
                                   record_until_unix=now + POST_RECORD_S,
                                   reason='WINDOW_END', test_id=test_id)
                        recording_marked = True
                require(inhibit.is_file(), 'Inhibit missing')
                try:
                    heartbeat()
                except (OSError, ValueError):
                    pass
                try:
                    diagnostic = api(8084, 'owner-diagnostics')
                    sample = diagnostic['brake_pwm']
                    stop = api(8084, 'production-stop')
                    telemetry = api(8082, 'telemetry')
                    armed, flight = telemetry['armed'], telemetry['flight_mode']
                except (OSError, ValueError, KeyError):
                    time.sleep(0.10)
                    continue
                require(stop['stop_latch'] is True and not stop['movement_allowed'],
                        'Owner no longer confirms STOP')
                if armed['state'] != 'FRESH' or flight['state'] != 'FRESH':
                    require(now < start and not saw_ready, 'HOLD/DISARMED telemetry became stale')
                    time.sleep(0.10)
                    continue
                require(armed['value'] == 'DISARMED' and flight['value']['custom_mode'] == 4,
                        'Pixhawk is no longer HOLD/DISARMED')
                phase = stop.get('brake_release')
                web = stop.get('web_brake') or {}
                fault = stop.get('brake_fault')
                saw_ready = saw_ready or phase == 'BENCH_READY'

                if announced and phase == 'BENCH_RELEASE' and not recording_marked:
                    _set_phase('RELEASE_ACTIVE', go_unix=start, test_id=test_id)

                # Attribute APPLY / expiry from phase/fault (no RELEASE injection here).
                if prev_phase == 'BENCH_RELEASE' and phase in ('BENCH_FINISHED', 'BENCH_READY', 'HOLD'):
                    if fault in ('BENCH_WINDOW_EXPIRED', 'BENCH_WEB_LEASE_LOST', 'BRAKE_OWNER_LEASE_LOST'):
                        apply_source = apply_source or 'WINDOW_EXPIRED'
                    elif fault == 'BENCH_STOP':
                        apply_source = apply_source or 'WEB_APPLY'
                    elif fault is None and last_pair == (999, 999):
                        apply_source = apply_source or 'WEB_APPLY_OR_FINISHED'
                    if terminal_at is None:
                        terminal_at = time.monotonic()
                        status_line(f'TERMINAL — {apply_source or fault}; запис ще 10 с')
                        if not recording_marked:
                            _set_phase('RECORDING', go_unix=start,
                                       record_until_unix=time.time() + POST_RECORD_S,
                                       reason=apply_source or fault, test_id=test_id)
                            recording_marked = True
                if phase == 'BENCH_FINISHED' and fault == 'BENCH_WINDOW_EXPIRED':
                    apply_source = 'WINDOW_EXPIRED'
                    if terminal_at is None:
                        terminal_at = time.monotonic()
                if phase == 'BENCH_FINISHED' and fault == 'BENCH_STOP':
                    apply_source = apply_source or 'WEB_APPLY'
                    if terminal_at is None:
                        terminal_at = time.monotonic()
                prev_phase = phase

                if not announced and phase == 'BENCH_FINISHED':
                    aborted = True
                    status_line(f'ABORTED — {fault}')
                    _set_phase('ABORTED', go_unix=start, reason=fault or 'BENCH_FINISHED', test_id=test_id)
                    break
                if sample['servo_state'] == 'FRESH' and sample['servo_received_unix_s'] != last_sample:
                    last_sample = sample['servo_received_unix_s']
                    last_pair = (sample['servo5_raw_us'], sample['servo6_raw_us'])
                    log.write(json.dumps({
                        'received_unix_s': last_sample,
                        'pwm': last_pair,
                        'rc8_us': sample.get('rc8_us'),
                        'phase': phase,
                        'fault': fault,
                        'ready_blocker': web.get('ready_blocker'),
                        'release_blocker': web.get('release_blocker'),
                        'setup_remaining_s': web.get('setup_remaining_s'),
                        'release_remaining_s': web.get('release_remaining_s'),
                        'test_phase': web.get('test_phase'),
                        'mode': web.get('mode'),
                        'apply_source': apply_source,
                    }, ensure_ascii=False) + '\n')
                    if last_pair == (999, 999) and stage in (0, 2):
                        stage += 1
                    elif last_pair == (2000, 2000) and stage == 1:
                        require(now >= start and announced, 'Unexpected PWM RELEASE before GO')
                        stage = 2
                    if stage == 3 and apply_observed_at is None:
                        apply_observed_at = time.monotonic()
                        apply_source = apply_source or 'WEB_APPLY'
                        status_line(f'APPLY — запис PWM 10 с; source={apply_source}')
                        if not recording_marked:
                            _set_phase('RECORDING', go_unix=start,
                                       record_until_unix=time.time() + POST_RECORD_S,
                                       reason=apply_source, test_id=test_id)
                            recording_marked = True
                    elif stage == 3 and apply_observed_at is not None:
                        require(last_pair == (999, 999), 'PWM changed during post-APPLY recording')
                if apply_observed_at is not None:
                    require(sample['servo_state'] == 'FRESH', 'Post-APPLY PWM not fresh')
                if phase == 'BENCH_READY' and web.get('mode') == 'WEB' and not announced:
                    remain = web.get('setup_remaining_s')
                    if now < start:
                        # Hold announcement until wall-clock GO; do not extend expired windows.
                        if isinstance(remain, (int, float)) and remain < MIN_SETUP_REMAIN_S:
                            aborted = True
                            status_line(
                                f'ABORTED — setup_remaining {remain}s < {MIN_SETUP_REMAIN_S}s before GO')
                            _set_phase('ABORTED', go_unix=start, reason='SETUP_REMAIN_LOW', test_id=test_id)
                            break
                        time.sleep(0.05)
                        continue
                    # GO gate itself must not block СТАРТ announcement.
                    blk = web.get('release_blocker')
                    require((blk is None or blk == GO_BLOCKER) and
                            sample['servo_state'] == 'FRESH' and last_pair == (999, 999),
                            f'No BENCH_READY at start: {phase} {fault} {web}')
                    require(isinstance(remain, (int, float)) and remain >= MIN_SETUP_REMAIN_S,
                            f'Insufficient setup_remaining at START: {remain}')
                    # Open GO on server before HMI may RELEASE.
                    _set_phase('GO_OPEN', go_unix=start, test_id=test_id)
                    print(f'BENCH_READY (WEB); PWM 999/999; setup_remaining_s={remain}', flush=True)
                    status_line(f'СТАРТ — WEB; залишок {remain:.1f} с')
                    announced = True
                time.sleep(0.035)
            summary = {
                'stage': stage,
                'apply_source': apply_source,
                'log': str(log_path),
                'announced': announced,
                'test_id': test_id,
                'release_window_s': RELEASE_WINDOW_S,
                'post_record_s': POST_RECORD_S,
                'profile_lead_s': PROFILE_LEAD_S,
                'min_setup_remain_s': MIN_SETUP_REMAIN_S,
            }
            print(json.dumps(summary, ensure_ascii=False), flush=True)
            if stage == 3:
                status_line(f'PWM_PASS — 999→2000→999; 10s; source={apply_source}')
                if not aborted:
                    _set_phase('DONE', go_unix=start, reason=apply_source or 'PWM_PASS', test_id=test_id)
            elif not state.read_text().startswith('ABORTED'):
                status_line('INCONCLUSIVE — full PWM sequence not observed')
                if not aborted:
                    _set_phase('DONE', go_unix=start, reason=apply_source or 'INCONCLUSIVE', test_id=test_id)
    finally:
        if state.read_text().startswith(('СТАРТ', 'APPLY —', 'SCHEDULED', 'TERMINAL', 'WINDOW_END')):
            status_line('ЗАВЕРШЕНО — restore HOLD-only')
        restore()
        print('HOLD-only and Pixhawk APPLY-only restored', flush=True)


if __name__ == '__main__':
    os.umask(0o022)
    if sys.argv[1:] == ['prepare']:
        prepare()
    elif sys.argv[1:] == ['restore']:
        restore()
    elif len(sys.argv) == 3 and sys.argv[1] == 'cycle':
        cycle_no_elrs(int(sys.argv[2]))
    else:
        raise SystemExit('Expected: prepare | restore | cycle START_EPOCH')
