"""Record a WEB MANUAL service release without sending a command.

A later approved run appends status samples here. This module opens no
socket and has no APPLY or RELEASE method. A long service release is one
that stays RELEASE for more than 15 seconds and is followed by APPLY.
"""

FIELDS = ('t_s', 'service_mode', 'command', 'permit', 'pwm', 'release_blocker', 'link')


def sample(clock_s, status, *, link):
    status = status if isinstance(status, dict) else {}
    pwm = status.get('pwm')
    return {
        't_s': float(clock_s),
        'service_mode': status.get('service_mode'),
        'command': status.get('command'),
        'permit': status.get('permit'),
        'pwm': list(pwm) if isinstance(pwm, (list, tuple)) else None,
        'release_blocker': status.get('release_blocker'),
        'link': bool(link),
    }


class ServiceRecord:
    def __init__(self):
        self.rows = []

    def add(self, clock_s, status, *, link):
        row = sample(clock_s, status, link=link)
        if self.rows and row['t_s'] < self.rows[-1]['t_s']:
            raise ValueError('sample clock moved backwards')
        self.rows.append(row)
        return row

    def release_span_s(self):
        times = [row['t_s'] for row in self.rows if row['command'] == 'RELEASE']
        if len(times) < 2:
            return 0.0
        return times[-1] - times[0]

    def covers_long_release(self, minimum_s=15.0):
        """True when RELEASE lasted past the minimum and the record ends on APPLY."""
        if not self.rows:
            return False
        return self.release_span_s() > minimum_s and self.rows[-1]['command'] == 'APPLY'
