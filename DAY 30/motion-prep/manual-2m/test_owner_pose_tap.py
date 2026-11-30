import csv
import io
import json
import math
from pathlib import Path
import os
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import analyze_manual_2m as analysis
from externalnav import ExternalNav
import install_owner_pose_tap as installer
from record_owner_2m import FIELDS, PoseRows, fetch
from test_manual_2m import T0, write_run


def sample(sequence, source=23, **extra):
    time_s = 20 + sequence / 30
    tap = dict(epoch='test', sequence=sequence, acquired_at=time_s, source=source,
               pose_valid=True, x_m=1.0, y_m=2.0, yaw_deg=-179., active_marker=source,
               quality=dict(reprojection_rmse_px=.4))
    return dict(snapshot_monotonic_s=time_s+.01, pose_tap=dict(tap, **extra))


class TapTests(unittest.TestCase):
    def test_snapshot_returns_flu_and_expires_without_camera_or_serial(self):
        now = [20.]
        owner = ExternalNav(SimpleNamespace(clock=lambda: now[0]), alignment_check=lambda: False,
                            write=lambda *_: self.fail('Unexpected serial write'))
        angle = math.radians(-35 / 2)
        owner.submit(dict(acquired_at=19.95, x=3., y=-4., z=0.,
                          q=[math.cos(angle), 0., 0., math.sin(angle)], source_marker=24,
                          tap=dict(quality=dict(reprojection_rmse_px=.25))))
        packet = owner.snapshot()
        tap = packet['pose_tap']
        self.assertEqual((tap['x_m'], tap['y_m'], tap['source']), (3., 4., 24))
        self.assertAlmostEqual(tap['yaw_deg'], 35.)
        self.assertEqual(tap['quality']['reprojection_rmse_px'], .25)
        self.assertFalse(packet['tx_enabled'])
        now[0] = 20.2
        self.assertFalse(owner.snapshot()['pose_tap']['pose_valid'])
        self.assertNotIn('x_m', owner.snapshot()['pose_tap'])

    def test_dedup_and_invalid_current_pose(self):
        rows = PoseRows(0)
        first = sample(1)
        self.assertEqual(rows.convert(first)['pose_valid'], 1)
        self.assertIsNone(rows.convert(first))
        first['snapshot_monotonic_s'] += .5
        invalid = rows.convert(first)
        self.assertEqual(invalid['pose_valid'], 0)
        self.assertNotIn('rover_world_x', invalid)
        self.assertIsNone(rows.convert(first))

    def test_same_frame_delta_and_source_change(self):
        rows = PoseRows(0)
        rows.convert(sample(1))
        second = rows.convert(sample(2, 24, comparison_source=23,
                                     comparison_pose=[1.03, 2.04, 179.]))
        self.assertAlmostEqual(second['same_frame_source_delta_position_m'], .05)
        self.assertAlmostEqual(second['same_frame_source_delta_yaw_deg'], 2)
        self.assertEqual(second['quality_reprojection_rmse_px'], .4)
        self.assertEqual(second['switch_event'], '23_TO_24')

    def test_epoch_change_stops_recording(self):
        rows = PoseRows(0)
        rows.convert(sample(1))
        with self.assertRaisesRegex(RuntimeError, 'restarted'):
            rows.convert(sample(2, epoch='restart'))

    def test_recorder_is_closed_to_active_tx_and_uses_only_loopback(self):
        reply = dict(sample(1), tx_enabled=False, sent=0,
                     geometry_mode='LEGACY_PLANAR_Z0_YAW_ONLY')
        def run(reply):
            return fetch(SimpleNamespace(open=lambda url, timeout: (
                self.assertEqual(url, 'http://127.0.0.1:8084/api/externalnav')
                or io.BytesIO(json.dumps(reply).encode()))))
        self.assertEqual(run(reply), reply)
        with self.assertRaisesRegex(RuntimeError, 'observe-only'):
            run(dict(reply, tx_enabled=True))

    def test_capture_csv_runs_cursor_analyzer(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            write_run(root)
            rows = PoseRows(T0.timestamp() - 20)
            with (root / 'pose.csv').open('w', newline='') as output:
                writer = csv.DictWriter(output, fieldnames=FIELDS)
                writer.writeheader()
                for i in range(671):
                    d = min(i / 300, 2.0)
                    source = 23 if i < 360 else 24
                    metadata = dict(x_m=d, y_m=0., yaw_deg=0.)
                    if i == 360:
                        metadata.update(comparison_source=23, comparison_pose=[d + .02, 0., 0.])
                    writer.writerow(rows.convert(sample(i, source, **metadata)))
            frames = analysis.load_poses(root / 'pose.csv')
            marks, notes = analysis.load_checkpoints(root / 'checkpoints.csv')
            summary, evidence = analysis.analyze(frames, marks, notes, owner_capture=True)
            self.assertEqual(summary['verdict'], 'SECTION_CANDIDATE', summary['issues'])
            self.assertGreater(summary['optical_quality']['samples'], 0)
            self.assertIsNotNone(evidence)
            frames[360]['same_frame_jump'] = None
            summary, evidence = analysis.analyze(frames, marks, notes, owner_capture=True)
            self.assertIn('SAME_FRAME_HANDOFF_EVIDENCE_MISSING', summary['issues'])
            self.assertIsNone(evidence)
            summary, _ = analysis.analyze(frames, marks, notes, owner_capture=False)
            self.assertIn('OWNER_CAPTURE_INCOMPLETE', summary['issues'])

    def test_package_install_and_rollback_on_fixture(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            payload, bundle = root / 'payload', root / 'bundle'
            payload.mkdir()
            original = Path(os.environ['POSE_TAP_FIXTURE'])
            for name in installer.FILES:
                destination = payload / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original / name, destination)
            before = installer.checksums(payload)
            installer.stage(payload, bundle)
            with patch.object(installer.os, 'geteuid', return_value=0), patch.object(installer, 'require_stopped'):
                installer.apply('install', payload, bundle)
                self.assertNotEqual(installer.checksums(payload), before)
                installer.apply('rollback', payload, bundle)
            self.assertEqual(installer.checksums(payload), before)
