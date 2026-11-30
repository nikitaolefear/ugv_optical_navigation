"""Record a manual 2 m pass from the existing loopback Owner, using HTTP GET only."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from threading import Event, Thread
import time
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler

from manual_2m_record import Checkpoints, PINS, sha256

URL = 'http://127.0.0.1:8084/api/externalnav'
FIELDS = (
    'timestamp', 'frame_index', 'SensorTimestamp', 'pose_valid', 'rover_world_x',
    'rover_world_y', 'rover_yaw', 'active_marker', 'pose_source_marker', 'fallback_used',
    'detected_ids', 'switch_event', 'same_frame_source_delta_position_m',
    'same_frame_source_delta_yaw_deg', 'quality_reprojection_rmse_px', 'reason',
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def fetch(opener):
    with opener.open(URL, timeout=.25) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise RuntimeError('Owner reply exceeds the pose-tap size limit')
    value = json.loads(raw)
    if value.get('tx_enabled') is not False or value.get('sent') != 0:
        raise RuntimeError('Owner must be observe-only with zero ExternalNav transmissions')
    if value.get('geometry_mode') != 'LEGACY_PLANAR_Z0_YAW_ONLY':
        raise RuntimeError('Owner must supply the planar v8 pose')
    if not isinstance(value.get('pose_tap'), dict):
        raise RuntimeError('Owner pose-tap endpoint is missing')
    return value


class PoseRows:
    def __init__(self, wall_offset):
        self.wall_offset = wall_offset
        self.epoch = self.key = self.last_source = None
        self.last_time = -math.inf

    def convert(self, reply):
        tap = reply['pose_tap']
        epoch, sequence = tap['epoch'], tap['sequence']
        if self.epoch is None:
            self.epoch = epoch
        if epoch != self.epoch:
            raise RuntimeError('Owner restarted during recording')
        if type(sequence) is not int or sequence < 0:
            raise RuntimeError('Invalid Owner sequence')
        now, acquired = reply['snapshot_monotonic_s'], tap.get('acquired_at')
        source = tap.get('source')
        xyz = (tap.get('x_m'), tap.get('y_m'), tap.get('yaw_deg'))
        valid = (tap['pose_valid'] is True and finite(now) and finite(acquired)
                 and 0 <= now - acquired <= .2 and source in (23, 24, 25) and all(map(finite, xyz)))
        key = (sequence, valid)
        if key == self.key:
            return None
        point = acquired if valid else now
        if not finite(point) or point <= self.last_time:
            return None
        self.key, self.last_time = key, point
        row = dict(timestamp=datetime.fromtimestamp(point + self.wall_offset, timezone.utc).isoformat(),
                   frame_index=sequence, pose_valid=int(valid), detected_ids='[]',
                   switch_event='NONE', reason=tap.get('reason'))
        if not valid:
            return row
        active = tap.get('active_marker')
        row.update(SensorTimestamp=tap.get('sensor_ns'), rover_world_x=xyz[0], rover_world_y=xyz[1],
                   rover_yaw=xyz[2], active_marker=active, pose_source_marker=source,
                   fallback_used=int(active != source), detected_ids=json.dumps(tap.get('detected_ids', [])),
                   switch_event=tap.get('event', 'NONE'),
                   quality_reprojection_rmse_px=(tap.get('quality') or {}).get('reprojection_rmse_px'))
        if self.last_source is not None and self.last_source != source:
            row['switch_event'] = f'{self.last_source}_TO_{source}'
            previous = tap.get('comparison_pose')
            if (tap.get('comparison_source') == self.last_source and isinstance(previous, list)
                    and len(previous) == 3 and all(map(finite, previous))):
                row['same_frame_source_delta_position_m'] = math.hypot(xyz[0]-previous[0], xyz[1]-previous[1])
                row['same_frame_source_delta_yaw_deg'] = (xyz[2]-previous[2]+180) % 360 - 180
        self.last_source = source
        return row


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--optical-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    verified = {name: sha256(args.optical_dir / name) for name in PINS}
    if verified != PINS:
        raise SystemExit('Optical assets do not match the Cursor baseline')
    opener = build_opener(ProxyHandler({}), NoRedirect())
    rows = PoseRows(time.time() - time.monotonic())
    first = rows.convert(fetch(opener))
    if not first or first['pose_valid'] != 1:
        raise SystemExit('A fresh optical pose is required before recording')
    args.out.mkdir(mode=0o700, parents=True, exist_ok=False)
    meta = args.out / 'meta.json'
    metadata = dict(capture='owner_pose_tap', inputs_sha256=verified, frame='WORLD_FLU_ROVER',
                    capture_complete=False)
    meta.write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    done = Event()
    errors = []
    marks = Checkpoints(args.out / 'checkpoints.csv')

    def record():
        try:
            with (args.out / 'pose.csv').open('x', newline='', encoding='utf-8') as output:
                writer = csv.DictWriter(output, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerow(first)
                while not done.wait(.02):
                    row = rows.convert(fetch(opener))
                    if row is not None:
                        writer.writerow(row)
                        output.flush()
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
            errors.append(error)
            done.set()
            print(f'Recording stopped: {error}. Stop the pass and press Enter.', file=sys.stderr, flush=True)

    thread = Thread(target=record)
    thread.start()
    finished = False
    try:
        print('Enter at 0 / 0.5 / 1 / 1.5 / 2 m; n NOTE; q to finish.', flush=True)
        for line in sys.stdin:
            if done.is_set():
                break
            if not marks.handle(line):
                finished = True
                break
    finally:
        done.set()
        thread.join()
        marks.close()
        metadata['capture_complete'] = finished and not errors
        meta.write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    return 0 if metadata['capture_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
