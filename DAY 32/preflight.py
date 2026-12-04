"""Read-only HOLD preflight from an observer PC."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import monotonic

INTEGRATION = Path(__file__).resolve().parents[1] / 'DAY 31/integration'
sys.path.insert(0, str(INTEGRATION))
from record_hold_stability import (HOLD_MODE, fc_reboot, fresh, release_blocked,
                                   remote_sample)


def expect(value, expected):
    return None if value is None else value == expected


def report(current, baseline=None):
    if current is None:
        return dict(pi_reachable=None, overall='UNKNOWN',
                    reason='SSH_OR_SAMPLE_UNAVAILABLE', physical_confirmation='OPERATOR_REQUIRED')
    same_boot = (expect(current.get('pi_boot_id'), baseline.get('pi_boot_id'))
                 if baseline and baseline.get('pi_boot_id') else None)
    same_owner = (expect(current.get('owner_pid'), baseline.get('owner_pid'))
                  if baseline and baseline.get('owner_pid') else None)
    usb = current.get('usb_events')
    continuous = (current.get('journal_covered') is True and same_boot is True
                  and baseline.get('journal_covered') is True
                  and bool(baseline.get('journal_cursor'))
                  and current.get('journal_anchor') == baseline['journal_cursor'])
    reboot = fc_reboot(current, baseline)
    if any(event['kind'] == 'usb_bootloader' for event in usb or []):
        reboot = True
    elif not continuous and reboot is not True:
        reboot = None
    apply_only, service = current.get('apply_only'), current.get('service')
    readback = ('FAIL' if any(value is not None and value != expected
                              for value, expected in ((apply_only, 1), (service, 0)))
                else 'PASS' if apply_only == 1 and service == 0 else 'UNKNOWN')
    age = current.get('heartbeat_age_s')
    checks = dict(
        owner_active=current.get('owner_active'),
        serial_sole_owner=current.get('serial_sole_owner'),
        heartbeat_fresh=None if age is None else fresh(age) and current.get('heartbeat_reason') is None,
        hold=expect(current.get('mode'), HOLD_MODE),
        disarmed=current.get('disarmed'),
        stop_latched=current.get('stop_latch'),
        inhibit=current.get('inhibit'),
        release_blocked=None if current.get('web_mode') is None else release_blocked(current),
        movement_blocked=expect(current.get('movement_allowed'), False),
        tx_blocked=expect(current.get('tx_enabled'), False) if current.get('sent') == 0 else (
            None if current.get('sent') is None else False),
        throttle_clear=expect(current.get('undervoltage_flags'), 0),
        pi_boot_unchanged=same_boot,
        owner_unchanged=same_owner,
        fc_uptime_available=True if current.get('fc_uptime_sources') else None,
        kernel_coverage=True if continuous else None,
        usb_clear=False if usb else True if continuous else None,
        no_fc_reboot=None if reboot is None else not reboot,
        apply_only=None if readback == 'UNKNOWN' else readback == 'PASS',
    )
    overall = ('BLOCKED' if False in checks.values() else
               'READY' if all(value is True for value in checks.values()) else 'UNKNOWN')
    return dict(pi_reachable=True, overall=overall, checks=checks,
                fc_mode=current.get('mode'), fc_reboot_detected=reboot,
                apply_only_readback=readback, physical_confirmation='OPERATOR_REQUIRED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', help='SSH user@host with trusted host key')
    parser.add_argument('--baseline', type=Path, help='Trusted sample saved after the hardware change')
    parser.add_argument('--save-sample', type=Path, help='New file in protected observer storage')
    args = parser.parse_args()
    baseline = json.loads(args.baseline.read_text(encoding='utf-8')) if args.baseline else None
    if baseline is not None and (not isinstance(baseline, dict) or not baseline.get('journal_cursor')):
        parser.error('Baseline has no kernel journal cursor')
    start = monotonic()
    try:
        current = remote_sample(args.target, (INTEGRATION / 'record_hold_stability.py').read_bytes(),
                                baseline.get('journal_cursor') if baseline else None, preflight=True)
    except (OSError, ValueError, subprocess.SubprocessError):
        current = None
    result = report(current, baseline)
    result['probe_elapsed_s'] = round(monotonic() - start, 3)
    if args.save_sample and current is not None:
        with args.save_sample.open('x', encoding='utf-8') as output:
            json.dump(current, output, indent=2, allow_nan=False)
    print(json.dumps(result, indent=2, allow_nan=False))
    return {'READY': 0, 'BLOCKED': 1, 'UNKNOWN': 2}[result['overall']]


if __name__ == '__main__':
    raise SystemExit(main())
