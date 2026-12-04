"""Normalize a read-only stream of WEB MANUAL status snapshots."""

import argparse
import json
import math
import sys


FIELDS = ('t_s', 'service_mode', 'command', 'permit', 'pwm', 'release_blocker', 'link')
MAX_GAP_S = 0.5


def sample(clock_s, status, *, link):
    clock_s = float(clock_s)
    if not math.isfinite(clock_s):
        raise ValueError('invalid sample clock')
    status = status if link is True and isinstance(status, dict) else {}
    pwm = status.get('pwm')
    return {
        't_s': clock_s,
        'service_mode': status.get('service_mode'),
        'command': status.get('command'),
        'permit': status.get('permit'),
        'pwm': list(pwm) if isinstance(pwm, (list, tuple)) else None,
        'release_blocker': status.get('release_blocker'),
        'link': link is True,
    }


def is_command(row, command, pwm):
    return (row['link'] and row['service_mode'] == 'WEB_MANUAL'
            and row['command'] == command and row['pwm'] == [pwm, pwm])


class ServiceRecord:
    def __init__(self):
        self.rows = []

    def add(self, clock_s, status, *, link):
        row = sample(clock_s, status, link=link)
        if self.rows and row['t_s'] <= self.rows[-1]['t_s']:
            raise ValueError('sample clock must increase')
        self.rows.append(row)
        return row

    def release_span_s(self):
        start = end = None
        for row in reversed(self.rows[:-1]):
            if not is_command(row, 'RELEASE', 2000) or row['permit'] != 'BENCH_RELEASE':
                break
            if end is None:
                end = row['t_s']
            if start is not None and start - row['t_s'] > MAX_GAP_S:
                break
            start = row['t_s']
        return 0.0 if start is None else end - start

    def covers_long_release(self, minimum_s=15.0):
        if len(self.rows) < 3:
            return False
        last, previous = self.rows[-1], self.rows[-2]
        return (is_command(last, 'APPLY', 999)
                and last['t_s'] - previous['t_s'] <= MAX_GAP_S
                and self.release_span_s() > minimum_s)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', help='New JSONL recording; input is JSONL on stdin')
    args = parser.parse_args()
    record = ServiceRecord()
    with open(args.output, 'x', encoding='utf-8', buffering=1) as output:
        for line in sys.stdin:
            item = json.loads(line)
            row = record.add(item['t_s'], item.get('status'), link=item['link'])
            output.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n')
    print(json.dumps({'samples': len(record.rows), 'release_span_s': record.release_span_s(),
                      'covers_long_release': record.covers_long_release()}))


if __name__ == '__main__':
    main()
