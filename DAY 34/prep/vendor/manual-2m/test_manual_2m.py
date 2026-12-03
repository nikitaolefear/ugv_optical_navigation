"""Offline tests: synthetic validator CSVs, no camera."""
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import analyze_manual_2m as analysis
import manual_2m_record as record

FIELDS = ['timestamp', 'frame_index', 'SensorTimestamp', 'pose_frame', 'pose_valid', 'active_marker',
          'pose_source_marker', 'fallback_used', 'detected_ids', 'rover_world_x', 'rover_world_y',
          'rover_yaw', 'switch_event', 'delta_position_m', 'same_frame_source_delta_position_m',
          'same_frame_source_delta_yaw_deg']
T0 = datetime(2026, 11, 30, 12, 0, tzinfo=timezone(timedelta(hours=2)))


def iso(seconds):
    return (T0 + timedelta(seconds=seconds)).isoformat(timespec='microseconds')


def write_run(root, *, speed=0.1, scale=1.0, gap=None, handoff_at=1.2, jump=0.03, skip=(), dt=0.033):
    root = Path(root)
    duration = 2.0 / speed
    rows, t, frame, active = [], -3.0, 0, 23
    while t <= duration + 3.0:
        frame += 1
        d = min(max(t, 0.0), duration) * speed
        x = 2.5 + d * scale
        valid = not (gap and gap[0] <= t < gap[1])
        event = 'NONE'
        if active == 23 and d >= handoff_at:
            active, event = 24, '23_TO_24'
        row = dict(timestamp=iso(t), frame_index=frame, SensorTimestamp=int((100 + t) * 1e9),
                   pose_frame='WORLD_FLU_ROVER', pose_valid=int(valid), active_marker=active,
                   pose_source_marker=active if valid else '', fallback_used=0,
                   detected_ids=json.dumps([23, 24] if 0.8 <= d <= 1.6 else [active]),
                   switch_event=event)
        if valid:
            row.update(rover_world_x=x, rover_world_y=0.01 * d, rover_yaw=0.5 * d)
        if event != 'NONE':
            row.update(delta_position_m=jump, same_frame_source_delta_position_m=jump,
                       same_frame_source_delta_yaw_deg=0.8)
        rows.append(row)
        t += dt
    with (root / 'pose.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    with (root / 'checkpoints.csv').open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=record.Checkpoints.FIELDS)
        writer.writeheader()
        for d in record.CHECKPOINTS_M:
            if d not in skip:
                writer.writerow(dict(timestamp=iso(d / speed), monotonic_s=0, kind='CHECKPOINT',
                                     distance_m=f'{d:.2f}', note=''))
        writer.writerow(dict(timestamp=iso(5), monotonic_s=0, kind='NOTE', distance_m='', note='helper ok'))


def run(**kwargs):
    with TemporaryDirectory() as root:
        write_run(root, **kwargs)
        frames = analysis.load_poses(Path(root) / 'pose.csv')
        marks, notes = analysis.load_checkpoints(Path(root) / 'checkpoints.csv')
        return analysis.analyze(frames, marks, notes)


class AnalysisTests(unittest.TestCase):
    def test_clean_pass_with_handoff_is_a_candidate(self):
        summary, evidence = run()
        self.assertEqual(summary['verdict'], 'SECTION_CANDIDATE', summary['issues'])
        self.assertEqual(summary['sources'], [23, 24])
        self.assertEqual(len(summary['transitions']), 1)
        self.assertAlmostEqual(summary['transitions'][0]['along_m'], 1.2, delta=0.01)
        self.assertAlmostEqual(summary['frames']['update_hz_median'], 1 / 0.033, delta=1.0)
        self.assertGreater(summary['frames']['valid_pose_hz_median'], 20.0)
        for c in summary['checkpoints']:
            self.assertLess(abs(c['along_error_m']), 0.01)
        self.assertEqual([s['source'] for s in evidence['allowed_sources']], [23, 24])
        self.assertEqual(evidence['status'], 'CANDIDATE_REQUIRES_OPERATOR_APPROVAL')

    def test_pose_gap_over_freshness_keeps_pending(self):
        summary, evidence = run(gap=(7.0, 7.4))
        self.assertEqual(summary['verdict'], 'PENDING')
        self.assertIn('POSE_GAP_EXCEEDS_FRESHNESS', summary['issues'])
        self.assertIsNone(evidence)

    def test_gap_at_checkpoint_reports_missing_pose(self):
        summary, _ = run(gap=(9.9, 10.3))
        self.assertIn('NO_POSE_AT_1.00_M', summary['issues'])

    def test_scale_error_is_detected(self):
        summary, _ = run(scale=1.12)
        self.assertIn('ALONG_ERROR_AT_1.00_M', summary['issues'])

    def test_handoff_jump_is_detected(self):
        summary, _ = run(jump=0.15)
        self.assertIn('HANDOFF_JUMP', summary['issues'])

    def test_missing_intermediate_checkpoint(self):
        summary, _ = run(skip=(1.5,))
        self.assertIn('CHECKPOINT_1.50_M_MISSING', summary['issues'])

    def test_main_writes_outputs(self):
        with TemporaryDirectory() as root:
            write_run(root)
            self.assertEqual(analysis.main([root]), 0)
            for name in ('report.md', 'summary.json', 'section-evidence.json'):
                self.assertTrue((Path(root) / name).exists(), name)
            self.assertIn('SECTION_CANDIDATE', (Path(root) / 'report.md').read_text(encoding='utf-8'))


class RecorderTests(unittest.TestCase):
    def test_checkpoint_sequence_notes_and_finish(self):
        with TemporaryDirectory() as root:
            marks = record.Checkpoints(Path(root) / 'checkpoints.csv')
            for _ in range(6):
                self.assertTrue(marks.handle('\n'))
            self.assertTrue(marks.handle('n marker 24 hidden\n'))
            self.assertFalse(marks.handle('q\n'))
            marks.close()
            with (Path(root) / 'checkpoints.csv').open(encoding='utf-8') as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual([r['distance_m'] for r in rows if r['kind'] == 'CHECKPOINT'],
                             ['0.00', '0.50', '1.00', '1.50', '2.00'])
            self.assertEqual(rows[5]['note'], 'EXTRA_ENTER_IGNORED')
            self.assertEqual(rows[6]['note'], 'marker 24 hidden')
            self.assertEqual(rows[-1]['kind'], 'FINISH')

    def test_existing_checkpoint_file_is_not_overwritten(self):
        with TemporaryDirectory() as root:
            (Path(root) / 'checkpoints.csv').write_text('x')
            with self.assertRaises(FileExistsError):
                record.Checkpoints(Path(root) / 'checkpoints.csv')

    def test_validator_uses_pinned_optical_dir_and_new_csv(self):
        import sys
        with TemporaryDirectory() as root:
            optical = Path(root) / 'optical'
            optical.mkdir()
            (optical / 'aruco_active_marker_selector_v8.py').write_text(
                'from pathlib import Path\nPROJECT_DIR = Path(__file__).resolve().parent\n')
            validator = Path(root) / 'validator.py'
            validator.write_text('import aruco_active_marker_selector_v8 as v8\n'
                                 'CSV_PATH = v8.PROJECT_DIR / "old.csv"\n'
                                 'def main():\n    return str(CSV_PATH)\n')
            saved = list(sys.path)
            try:
                module = record.load_validator(optical, validator, Path(root) / 'run' / 'pose.csv')
                self.assertEqual(module.main(), str(Path(root) / 'run' / 'pose.csv'))
            finally:
                sys.path[:] = saved
                sys.modules.pop('aruco_active_marker_selector_v8', None)

    def test_pin_mismatch_refuses(self):
        with TemporaryDirectory() as root:
            for name in record.PINS:
                (Path(root) / name).write_bytes(b'not the payload')
            validator = Path(root) / 'validator.py'
            validator.write_text('')
            with self.assertRaises(SystemExit):
                record.verify_inputs(root, validator)


if __name__ == '__main__':
    unittest.main(verbosity=2)
