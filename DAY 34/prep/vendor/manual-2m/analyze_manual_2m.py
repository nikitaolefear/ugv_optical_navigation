"""Offline analysis of one manual 2 m roll (pose.csv + checkpoints.csv). Stdlib only.

Outputs report.md, summary.json and section-evidence.json in the run directory.
section-evidence.json is a proposal for confirmed_sections; it is not an approval.
"""
import argparse
import csv
from datetime import datetime
import json
import math
from pathlib import Path

FRESHNESS_S = 0.2  # Owner pose freshness used by the FIRST-RUN gates.
LIMITS = dict(along_error_m=0.10, cross_track_m=0.10, yaw_drift_deg=5.0,
              max_gap_s=FRESHNESS_S, same_frame_jump_m=0.10)


def wrap(deg):
    return (deg + 180.0) % 360.0 - 180.0


def stamp(text):
    return datetime.fromisoformat(text).timestamp()


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def load_poses(path):
    frames = []
    with Path(path).open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            pose = tuple(number(row.get(k)) for k in ('rover_world_x', 'rover_world_y', 'rover_yaw'))
            valid = row.get('pose_valid') == '1' and None not in pose
            source = row.get('pose_source_marker') or ''
            frames.append(dict(
                t=stamp(row['timestamp']), frame=int(row['frame_index']),
                sensor_ns=number(row.get('SensorTimestamp')), valid=valid,
                x=pose[0], y=pose[1], yaw=pose[2],
                active=row.get('active_marker') or '', source=int(source) if source else None,
                fallback=row.get('fallback_used') == '1',
                ids=json.loads(row.get('detected_ids') or '[]'),
                event=row.get('switch_event') or 'NONE',
                temporal_jump=number(row.get('delta_position_m')),
                same_frame_jump=number(row.get('same_frame_source_delta_position_m')),
                same_frame_yaw=number(row.get('same_frame_source_delta_yaw_deg')),
                reprojection_rmse_px=number(row.get('quality_reprojection_rmse_px'))))
    return frames


def load_checkpoints(path):
    marks, notes = {}, []
    with Path(path).open(newline='', encoding='utf-8') as handle:
        for row in csv.DictReader(handle):
            if row['kind'] == 'CHECKPOINT':
                marks[float(row['distance_m'])] = stamp(row['timestamp'])
            elif row['kind'] == 'NOTE':
                notes.append(dict(t=stamp(row['timestamp']), note=row['note']))
    return marks, notes


def pose_at(valid, t):
    """Interpolate between bracketing valid poses no more than FRESHNESS_S apart."""
    before = [f for f in valid if f['t'] <= t]
    after = [f for f in valid if f['t'] >= t]
    if not before or not after:
        return None
    a, b = before[-1], after[0]
    if b['t'] - a['t'] > FRESHNESS_S:
        return None
    k = 0.0 if b['t'] == a['t'] else (t - a['t']) / (b['t'] - a['t'])
    return dict(x=a['x'] + k * (b['x'] - a['x']), y=a['y'] + k * (b['y'] - a['y']),
                yaw=a['yaw'] + k * wrap(b['yaw'] - a['yaw']), source=a['source'] if k < .5 else b['source'])


def analyze(frames, marks, notes, *, owner_capture=None):
    valid = [f for f in frames if f['valid']]
    issues = []
    if 0.0 not in marks or len(marks) < 2:
        return dict(verdict='INCOMPLETE', issues=['CHECKPOINT_0_AND_ONE_MORE_REQUIRED']), None
    t0, t_end = marks[0.0], marks[max(marks)]
    section = [f for f in frames if t0 <= f['t'] <= t_end]
    section_valid = [f for f in section if f['valid']]
    poses = {d: pose_at(valid, t) for d, t in sorted(marks.items())}
    p0, p_end = poses[0.0], poses[max(marks)]
    checkpoints = []
    if p0 is None or p_end is None:
        issues.append('NO_POSE_AT_SECTION_ENDS')
        axis = None
    else:
        dx, dy = p_end['x'] - p0['x'], p_end['y'] - p0['y']
        length = math.hypot(dx, dy)
        axis = (dx / length, dy / length) if length > 1e-6 else None
        if axis is None:
            issues.append('NO_MEASURED_MOTION')
    for d, p in sorted(poses.items()):
        row = dict(distance_m=d, time=marks[d] - t0, pose=p is not None)
        if p is None:
            issues.append(f'NO_POSE_AT_{d:.2f}_M')
        elif axis is not None:
            rx, ry = p['x'] - p0['x'], p['y'] - p0['y']
            along = rx * axis[0] + ry * axis[1]
            cross = -rx * axis[1] + ry * axis[0]
            row.update(x=p['x'], y=p['y'], yaw=p['yaw'], source=p['source'],
                       along_m=along, along_error_m=along - d, cross_track_m=cross,
                       yaw_change_deg=wrap(p['yaw'] - p0['yaw']))
            if abs(along - d) > LIMITS['along_error_m']:
                issues.append(f'ALONG_ERROR_AT_{d:.2f}_M')
            if abs(cross) > LIMITS['cross_track_m']:
                issues.append(f'CROSS_TRACK_AT_{d:.2f}_M')
        checkpoints.append(row)
    for d in (0.5, 1.0, 1.5, 2.0):
        if d not in marks:
            issues.append(f'CHECKPOINT_{d:.2f}_M_MISSING')

    gaps = [(b['t'] - a['t'], a, b) for a, b in zip(section_valid, section_valid[1:])]
    if section_valid:
        gaps = [(section_valid[0]['t'] - t0, None, section_valid[0])] + gaps + \
               [(t_end - section_valid[-1]['t'], section_valid[-1], None)]
    max_gap = max((g for g, _, _ in gaps), default=t_end - t0)
    stale = [g for g, _, _ in gaps if g > FRESHNESS_S]
    if max_gap > LIMITS['max_gap_s']:
        issues.append('POSE_GAP_EXCEEDS_FRESHNESS')
    yaw_drift = max((abs(wrap(f['yaw'] - p0['yaw'])) for f in section_valid), default=None) if p0 else None
    if yaw_drift is not None and yaw_drift > LIMITS['yaw_drift_deg']:
        issues.append('YAW_DRIFT')

    def along_of(f):
        if axis is None:
            return None
        return (f['x'] - p0['x']) * axis[0] + (f['y'] - p0['y']) * axis[1]

    segments = []
    for f in section_valid:
        if not segments or segments[-1]['source'] != f['source']:
            segments.append(dict(source=f['source'], start_t=f['t'] - t0, frames=0,
                                 along_from_m=along_of(f)))
        seg = segments[-1]
        seg.update(end_t=f['t'] - t0, along_to_m=along_of(f))
        seg['frames'] += 1
    transitions = []
    for f in section:
        if f['event'] != 'NONE':
            transitions.append(dict(time=f['t'] - t0, frame=f['frame'], event=f['event'],
                                    active=f['active'], source=f['source'],
                                    along_m=along_of(f) if f['valid'] else None,
                                    temporal_jump_m=f['temporal_jump'],
                                    same_frame_jump_m=f['same_frame_jump'],
                                    same_frame_yaw_deg=f['same_frame_yaw']))
    jumps = [t['same_frame_jump_m'] for t in transitions if t['same_frame_jump_m'] is not None]
    if jumps and max(jumps) > LIMITS['same_frame_jump_m']:
        issues.append('HANDOFF_JUMP')
    if owner_capture is not None:
        if owner_capture is not True:
            issues.append('OWNER_CAPTURE_INCOMPLETE')
        if any(a['source'] != b['source'] and b['same_frame_jump'] is None
               for a, b in zip(section_valid, section_valid[1:])):
            issues.append('SAME_FRAME_HANDOFF_EVIDENCE_MISSING')
    if any(f['fallback'] for f in section_valid):
        issues.append('FALLBACK_SOURCE_USED')
    frame_dt = [b['sensor_ns'] - a['sensor_ns'] for a, b in zip(section, section[1:])
                if a['sensor_ns'] is not None and b['sensor_ns'] is not None]
    wall_dt = [b['t'] - a['t'] for a, b in zip(section, section[1:]) if b['t'] > a['t']]
    median_dt_s = (sorted(frame_dt)[len(frame_dt) // 2] / 1e9) if frame_dt else (
        sorted(wall_dt)[len(wall_dt) // 2] if wall_dt else None)
    update_hz = (1.0 / median_dt_s) if median_dt_s and median_dt_s > 0 else None
    valid_wall_dt = [b['t'] - a['t'] for a, b in zip(section_valid, section_valid[1:]) if b['t'] > a['t']]
    valid_hz = (1.0 / sorted(valid_wall_dt)[len(valid_wall_dt) // 2]
                if valid_wall_dt else None)
    summary = dict(
        verdict='SECTION_CANDIDATE' if not issues else 'PENDING',
        issues=sorted(set(issues)), limits=LIMITS,
        frames=dict(total=len(frames), section=len(section), section_valid=len(section_valid),
                    section_valid_ratio=len(section_valid) / len(section) if section else 0.0,
                    multi_id_frames=sum(1 for f in section if len(f['ids']) >= 2),
                    sensor_interval_ms_median=(median_dt_s * 1000.0) if median_dt_s else None,
                    update_hz_median=update_hz, valid_pose_hz_median=valid_hz),
        timing=dict(section_s=t_end - t0, max_valid_gap_s=max_gap, gaps_over_freshness=len(stale),
                    mean_speed_mps=(max(marks) / (t_end - t0)) if t_end > t0 else None),
        yaw_drift_deg=yaw_drift, checkpoints=checkpoints, segments=segments,
        transitions=transitions, sources=sorted({s['source'] for s in segments}),
        notes=[dict(time=n['t'] - t0, note=n['note']) for n in notes])
    if owner_capture is not None:
        residuals = sorted(f['reprojection_rmse_px'] for f in section_valid
                           if f.get('reprojection_rmse_px') is not None)
        summary['optical_quality'] = dict(
            samples=len(residuals), median_reprojection_rmse_px=residuals[len(residuals)//2] if residuals else None)
    evidence = None
    if summary['verdict'] == 'SECTION_CANDIDATE':
        evidence = dict(section_m=[0.0, max(marks)], status='CANDIDATE_REQUIRES_OPERATOR_APPROVAL',
                        allowed_sources=[dict(source=s['source'], along_from_m=s['along_from_m'],
                                              along_to_m=s['along_to_m']) for s in segments],
                        max_valid_gap_s=max_gap, freshness_s=FRESHNESS_S)
    return summary, evidence


def fmt(value, digits=3):
    return '—' if value is None else f'{value:.{digits}f}'


def report(summary, meta):
    lines = ['# Ручний прохід 2 м — автоматичний аналіз', '',
             f"Вердикт: **{summary['verdict']}**" + (f" ({', '.join(summary['issues'])})" if summary.get('issues') else ''), '']
    if 'frames' not in summary:
        return '\n'.join(lines) + '\n'
    fr, tm = summary['frames'], summary['timing']
    lines += [f"Кадри секції: {fr['section']} (валідних {fr['section_valid']}, "
              f"{fr['section_valid_ratio'] * 100:.1f} %), з ≥2 ID: {fr['multi_id_frames']}.",
              f"Частота оновлення: кадри {fmt(fr.get('update_hz_median'), 1)} Гц, "
              f"валідна поза {fmt(fr.get('valid_pose_hz_median'), 1)} Гц "
              f"(медіанний інтервал {fmt(fr.get('sensor_interval_ms_median'), 1)} мс).",
              f"Тривалість {fmt(tm['section_s'], 2)} с, середня швидкість {fmt(tm['mean_speed_mps'])} м/с, "
              f"найбільший пропуск пози {fmt(tm['max_valid_gap_s'])} с (межа {FRESHNESS_S} с), "
              f"пропусків понад межу: {tm['gaps_over_freshness']}. Дрейф yaw {fmt(summary['yaw_drift_deg'], 2)}°.", '',
              '| Репер, м | Поза | Уздовж, м | Похибка, м | Поперек, м | Δyaw, ° | Source |',
              '|---|---|---|---|---|---|---|']
    for c in summary['checkpoints']:
        lines.append(f"| {c['distance_m']:.2f} | {'так' if c['pose'] else 'НІ'} | {fmt(c.get('along_m'))} | "
                     f"{fmt(c.get('along_error_m'))} | {fmt(c.get('cross_track_m'))} | "
                     f"{fmt(c.get('yaw_change_deg'), 2)} | {c.get('source', '—')} |")
    lines += ['', 'Сегменти source: ' + ('; '.join(
        f"ID{s['source']} {fmt(s['along_from_m'], 2)}…{fmt(s['along_to_m'], 2)} м ({s['frames']} кадрів)"
        for s in summary['segments']) or '—'), '']
    if summary['transitions']:
        lines += ['Переходи:', ''] + [
            f"- {t['event']} на {fmt(t['along_m'], 2)} м, t={fmt(t['time'], 2)} с, "
            f"стрибок між кадрами {fmt(t['temporal_jump_m'])} м, у тому самому кадрі {fmt(t['same_frame_jump_m'])} м"
            for t in summary['transitions']] + ['']
    if summary['notes']:
        lines += ['Нотатки оператора:', ''] + [f"- t={fmt(n['time'], 2)} с: {n['note']}" for n in summary['notes']] + ['']
    if meta:
        lines += ['Вхідні хеші: ' + ', '.join(f'{k}={v[:12]}' for k, v in sorted(meta.get('inputs_sha256', {}).items()))]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('run_dir', type=Path)
    args = parser.parse_args(argv)
    frames = load_poses(args.run_dir / 'pose.csv')
    marks, notes = load_checkpoints(args.run_dir / 'checkpoints.csv')
    meta_path = args.run_dir / 'meta.json'
    meta = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else None
    owner_capture = (meta.get('capture_complete') is True
                     if meta and meta.get('capture') == 'owner_pose_tap' else None)
    summary, evidence = analyze(frames, marks, notes, owner_capture=owner_capture)
    if evidence is not None and meta:
        evidence['inputs_sha256'] = meta.get('inputs_sha256')
    (args.run_dir / 'summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    (args.run_dir / 'report.md').write_text(report(summary, meta), encoding='utf-8')
    if evidence is not None:
        (args.run_dir / 'section-evidence.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(f"{summary['verdict']} {' '.join(summary.get('issues', []))}")
    return 0 if summary['verdict'] == 'SECTION_CANDIDATE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
