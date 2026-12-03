"""Manual 2 m roll recording with the existing rover validator as the only camera client.

The navigation algorithm is not changed: the unmodified
aruco_rover_pose2d_dynamic_validate.py runs v8 + pose_transform_2d from the
pinned active optical payload. This wrapper only redirects its CSV to a new
directory and records operator checkpoints in the same wall clock.
No serial, MAVLink, motor or brake output.

Enter            next checkpoint (0.00, 0.50, 1.00, 1.50, 2.00 m)
n <text> Enter   note (stop, slip, marker hidden, ...)
q Enter          finish after the final stationary frames (same as Ctrl+C)
"""
import argparse
import csv
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import socket
import sys
import threading
import time

CHECKPOINTS_M = (0.0, 0.5, 1.0, 1.5, 2.0)
# Active DAY 30 payload (/var/lib/ugv-day30-4e59f5a/payload/optical) and the tracked validator.
PINS = {
    'aruco_active_marker_selector_v8.py': '5bd95938835368d5bb8dfb62608657e3936c5d8aede428c10f1f0b1a9e08230a',
    'pose_transform_2d.py': '0580d2324699e65b2cc1cfb8f6a7886b8960e0a6c8731e18d6da1ae0a8ee5d4a',
    'pose_transform_3d.py': '221b704836a55cbec13691d44406954c10079bdc7539018e0f06d265b26bfbeb',
    'marker_map.json': 'b1a0707d53614c83869e4adffd5ab0d82a9a593969cc1fd606c4b0fabe49039d',
    'camera_calibration_fisheye.npz': 'ca315d373b97009a32c5e8c4b1b6fd8c5db651fc73db667c3b5d37167f45cf10',
    'rover_config.json': '855c55022ec6fce6462f4e0df916bba490cdeab5fda66f64ba0492b1d9e68643',
}
VALIDATOR_SHA256 = '61d4245d007bdf550132e03ed7a03c15582ffa84e880680c8858c07475c6cc51'


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_inputs(optical_dir, validator):
    found = {name: sha256(Path(optical_dir) / name) for name in PINS}
    found['validator'] = sha256(validator)
    wrong = [name for name, value in found.items()
             if value != (VALIDATOR_SHA256 if name == 'validator' else PINS[name])]
    if wrong:
        raise SystemExit('Pinned input mismatch: ' + ', '.join(wrong))
    return found


def wall_stamp():
    return datetime.now().astimezone().isoformat(timespec='microseconds')


class Checkpoints:
    FIELDS = ('timestamp', 'monotonic_s', 'kind', 'distance_m', 'note')

    def __init__(self, path):
        self.file = Path(path).open('x', newline='', encoding='utf-8')
        self.writer = csv.DictWriter(self.file, fieldnames=self.FIELDS)
        self.writer.writeheader()
        self.file.flush()
        self.index = 0
        self.lock = threading.Lock()

    def handle(self, line):
        """Return False when the operator asked to finish."""
        text = line.strip()
        row = dict(timestamp=wall_stamp(), monotonic_s=f'{time.monotonic():.6f}',
                   kind='', distance_m='', note='')
        if text.lower() == 'q':
            row.update(kind='FINISH')
            result = False
        elif text[:1].lower() == 'n':
            row.update(kind='NOTE', note=text[1:].strip()[:200])
            result = True
        elif text == '':
            if self.index >= len(CHECKPOINTS_M):
                row.update(kind='NOTE', note='EXTRA_ENTER_IGNORED')
            else:
                row.update(kind='CHECKPOINT', distance_m=f'{CHECKPOINTS_M[self.index]:.2f}')
                self.index += 1
            result = True
        else:
            row.update(kind='NOTE', note=('UNRECOGNIZED:' + text)[:200])
            result = True
        with self.lock:
            self.writer.writerow(row)
            self.file.flush()
        label = row['distance_m'] and f"{row['distance_m']} m" or row['kind']
        print(f'[{row["timestamp"]}] {label} {row["note"]}', flush=True)
        return result

    def close(self):
        self.file.close()


def load_validator(optical_dir, validator, csv_path):
    sys.path[:0] = [str(optical_dir)]
    spec = importlib.util.spec_from_file_location('manual_2m_validator', validator)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if Path(module.v8.__file__).resolve().parent != Path(optical_dir).resolve():
        raise SystemExit('v8 was not imported from the pinned optical directory')
    module.CSV_PATH = Path(csv_path)
    return module


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--optical-dir', required=True, type=Path)
    parser.add_argument('--validator', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path, help='New directory; must not exist')
    args = parser.parse_args(argv)
    hashes = verify_inputs(args.optical_dir, args.validator)
    args.out.mkdir(mode=0o700)
    meta = dict(kind='UGV_MANUAL_2M_ROLL', host=socket.gethostname(), started_at=wall_stamp(),
                optical_dir=str(args.optical_dir.resolve()), inputs_sha256=hashes,
                checkpoints_m=list(CHECKPOINTS_M), pid=os.getpid())
    try:
        meta['boot_id'] = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
    except OSError:
        meta['boot_id'] = None
    (args.out / 'meta.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')
    validator = load_validator(args.optical_dir, args.validator, args.out / 'pose.csv')
    marks = Checkpoints(args.out / 'checkpoints.csv')

    def operator_input():
        for line in sys.stdin:
            if not marks.handle(line):
                os.kill(os.getpid(), signal.SIGINT)
                return

    print('Wait for "rover HOME pose" (stable ID23 baseline). Then Enter at each front-datum mark: '
          '0.00 when motion starts, 0.50, 1.00, 1.50, 2.00. Hold still 3 s, then q.', flush=True)
    threading.Thread(target=operator_input, name='checkpoints', daemon=True).start()
    try:
        return validator.main()
    finally:
        marks.close()
        meta['finished_at'] = wall_stamp()
        (args.out / 'meta.json').write_text(json.dumps(meta, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    raise SystemExit(main())
