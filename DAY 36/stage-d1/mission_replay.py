"""Pass D1/D2 evidence into the existing MissionBackend on mock outputs.

The pose uses the backend's optical contract. A VALID twist is carried as
gyro rates so the backend runs estimate_planar_twist itself. D2, an IPC ACK,
and a zero duty are not copied in as speed or as a physical brake state.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_ROOT / 'DAY 36' / 'stage-c1'))

from mission_backend import ADMISSION, MissionBackend, home_target_route  # noqa: E402


def isolated_backend():
    backend = MissionBackend()
    backend.activate_isolated_test()
    backend.prepare(home_target_route())
    backend.admit(ADMISSION)
    backend.start()
    return backend


def backend_pose(sample, assessment, *, now, disarmed=True, heartbeat_age_s=0.1):
    age = float(now) - float(sample.acquired_at)
    pose = {
        'now': float(now),
        'pose_fresh': sample.fresh is True,
        'pose_age_s': age,
        'reason': 'VALID_POSE' if sample.fresh is True else 'LOST',
        'marker': sample.marker,
        'rover_world_x': sample.x_m,
        'rover_world_y': sample.y_m,
        'rover_yaw': math.degrees(sample.yaw_rad),
        'optical_measurement': {
            'acquired_at': sample.acquired_at,
            'age_s': age,
            'fresh': sample.fresh is True,
            'source_marker': sample.marker,
        },
        'fc': {
            'disarmed': disarmed is True,
            'heartbeat_age_s': float(heartbeat_age_s),
        },
    }
    boot_ms = assessment.time_boot_ms
    if type(boot_ms) in (int, float) and assessment.reason != 'FOREIGN_SOURCE':
        pose['time_boot_ms'] = boot_ms
    if assessment.state == 'VALID':
        pose['gyro'] = {
            'measured_at': assessment.attitude_received_at,
            'roll_rad_s': assessment.roll_rad_s,
            'pitch_rad_s': assessment.pitch_rad_s,
            'yaw_rad_s': assessment.yaw_rad_s,
        }
    return pose


def feed(backend, tracker, sample, cache, now, *, disarmed=True, heartbeat_age_s=0.1, ack_age=None):
    assessment = tracker.assess(sample, cache, now=now)
    pose = backend_pose(
        sample, assessment, now=now, disarmed=disarmed, heartbeat_age_s=heartbeat_age_s,
    )
    if 'speed_m_s' in pose or 'brake_physical' in pose or 'duty' in pose:
        raise RuntimeError('Replay injected speed, brake, or duty')
    if ack_age is not None:
        pose['ipc_ack_age_s'] = ack_age
    status = backend.tick(pose)
    return assessment, pose, status
