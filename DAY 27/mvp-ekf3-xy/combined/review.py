"""Offline static EKF evidence review. Hardware and rollback checks stay operator-owned."""
import argparse
import json
import math
import re


def assess(status, records, north, east, cores):
    """Check evidence from one Owner window and one matching DataFlash log."""
    before, after = status['anchor_before'], status['anchor_after']
    if (status['state'] != 'TERMINAL' or status['reason'] != 'POSE_OR_ALIGNMENT_LOST'
            or status['transport_held'] or not before or not after or not status['sent']):
        return ['WINDOW_OR_CLOCK_EVIDENCE_MISSING']

    def offset(anchor):
        return anchor['fc_ns'] - (anchor['before_ns'] + anchor['after_ns']) // 2

    skew = abs(offset(before) - offset(after))
    if (not before['after_ns'] <= status['started'] * 1e9
            or not after['before_ns'] > status['stopped'] * 1e9
            or any(not 0 <= a['after_ns'] - a['before_ns'] <= 50_000_000 for a in (before, after))
            or skew > before['error_ns'] + after['error_ns'] + 2_000_000):
        return ['WINDOW_CLOCKS_DISAGREE']
    error = max(before['error_ns'], after['error_ns']) + skew
    fc_offset = offset(before)
    lower = (status['started'] * 1e9 + fc_offset + error) / 1000
    upper = (status['stopped'] * 1e9 + fc_offset - error) / 1000
    sent = {entry[0] for entry in status['sent']}
    captures = set()
    source = {}
    aiding = {}
    primary = set()
    duplicate = False
    for row in records:
        when = row.get('TimeUS', 0)
        if not lower <= when <= upper:
            continue
        kind = row.get('mavpackettype')
        if kind == 'VISP' and row.get('RTimeUS') in sent and row.get('Ign') == 0:
            duplicate |= row['RTimeUS'] in captures
            captures.add(row['RTimeUS'])
        elif kind == 'XKFS':
            source.setdefault(row.get('C'), set()).add(row.get('SS'))
        elif kind == 'MSG':
            match = re.fullmatch(r'EKF3 IMU([0-9]+) is using external nav data', row.get('Message', ''))
            if match:
                aiding[int(match[1])] = when
        elif kind == 'XKF4' and row.get('SS', 0) & 16 and not row.get('SS', 0) & (128 | 1024):
            primary.add(row.get('PI'))

    reasons = []
    if not cores or any(source.get(core) != {1} for core in cores):
        reasons.append('SRC2_NOT_CONFIRMED_PER_CORE')
    if len(captures) < 8 or duplicate:
        reasons.append('VISP_RECEIPT_NOT_CORRELATED')
    if len(primary) != 1 or not primary <= aiding.keys() or not primary <= cores:
        reasons.append('PRIMARY_CORE_AIDING_NOT_CONFIRMED')
    aided_after = max((aiding.get(core, float('inf')) for core in primary), default=float('inf'))
    xy = []
    for received, boot_ms, x, y, _z, sample in status['local_samples']:
        if (sample and math.isfinite(x) and math.isfinite(y)
                and 0 <= received - sample[0] <= .5 and sample[1] & 16
                and not sample[1] & (128 | 1024)
                and aided_after <= boot_ms * 1000 <= upper
                and abs(received * 1e9 + fc_offset - boot_ms * 1e6) <= 500_000_000):
            xy.append((received, x, y))
    if (len(xy) < 8 or xy[-1][0] - xy[0][0] < 1.0
            or status['stopped'] - xy[-1][0] > .5
            or any(b[0] - a[0] > .5 for a, b in zip(xy, xy[1:]))):
        reasons.append('FRESH_ABSOLUTE_XY_NOT_SUSTAINED')
    elif any(math.hypot(x - north, y - east) > .05 for _, x, y in xy):
        reasons.append('STATIC_XY_EXCEEDS_5_CM')
    return reasons


def main():
    from pymavlink.DFReader import DFReader_binary

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('status', type=argparse.FileType())
    parser.add_argument('dataflash')
    parser.add_argument('--north', required=True, type=float)
    parser.add_argument('--east', required=True, type=float)
    parser.add_argument('--core', required=True, type=int, action='append')
    args = parser.parse_args()
    if not all(math.isfinite(x) for x in (args.north, args.east)):
        parser.error('finite surveyed coordinates required')
    log = DFReader_binary(args.dataflash)
    records = (msg.to_dict() for msg in iter(log.recv_msg, None))
    reasons = assess(json.load(args.status), records, args.north, args.east, set(args.core))
    print(json.dumps(dict(ekf_evidence='INCONCLUSIVE' if reasons else 'PASS', reasons=reasons)))
    return 2 if reasons else 0


if __name__ == '__main__':
    raise SystemExit(main())
