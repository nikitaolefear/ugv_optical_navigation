#!/usr/bin/env python3
"""Observe-only probe for ArUco ID 24 ExternalNav readiness. No TX."""
from __future__ import annotations

import json
import math
import statistics
import time
import urllib.request
from pathlib import Path

TARGET = 24
SAMPLES = 20
INTERVAL_S = 0.25


def http(path, *, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def load_map():
    path = Path("/var/lib/ugv-day30-4e59f5a/payload/optical/marker_map.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    markers = data.get("markers") or data.get("marker") or data
    entry = None
    if isinstance(markers, dict):
        entry = markers.get(str(TARGET)) or markers.get(TARGET)
    elif isinstance(markers, list):
        for item in markers:
            if isinstance(item, dict) and item.get("id") in (TARGET, str(TARGET)):
                entry = item
                break
    return path, data, entry


def extract_pose(nav: dict):
    optical = nav.get("optical_measurement") or {}
    # Prefer Owner-reported body/route pose if present.
    for key in ("pose", "route_pose", "body_pose", "nav_pose"):
        pose = nav.get(key)
        if isinstance(pose, dict) and any(k in pose for k in ("x", "y", "z", "yaw", "yaw_rad")):
            return "nav", pose, optical
    # Fallback: camera optical transform translation as range hint only.
    t = None
    mat = optical.get("T_Coptical_M")
    if isinstance(mat, list) and len(mat) >= 3:
        try:
            t = {
                "x_cam_m": float(mat[0][3]),
                "y_cam_m": float(mat[1][3]),
                "z_cam_m": float(mat[2][3]),
                "range_m": math.sqrt(
                    float(mat[0][3]) ** 2 + float(mat[1][3]) ** 2 + float(mat[2][3]) ** 2
                ),
            }
        except (TypeError, ValueError, IndexError):
            t = None
    return "optical_only", t, optical


def main():
    map_path, map_data, map_entry = load_map()
    alignment = http("/api/alignment-status")
    samples = []
    for _ in range(SAMPLES):
        nav = http("/api/externalnav")
        kind, pose, optical = extract_pose(nav)
        samples.append(
            {
                "marker": nav.get("marker"),
                "reason": nav.get("reason"),
                "pose_fresh": nav.get("pose_fresh"),
                "pose_age_s": nav.get("pose_age_s"),
                "tx_enabled": nav.get("tx_enabled"),
                "sent": nav.get("sent"),
                "finite_pose_count": nav.get("finite_pose_count"),
                "alignment_verified_nav": nav.get("alignment_verified"),
                "kind": kind,
                "pose": pose,
                "source_marker": optical.get("source_marker"),
                "optical_fresh": optical.get("fresh"),
                "optical_age_s": optical.get("age_s"),
                "physical_alignment_verified": optical.get("physical_alignment_verified"),
            }
        )
        time.sleep(INTERVAL_S)

    marker_ok = all(s.get("marker") == TARGET and s.get("source_marker") == TARGET for s in samples)
    valid_ok = all(s.get("reason") == "VALID_POSE" and s.get("pose_fresh") is True for s in samples)
    ages = [s.get("pose_age_s") for s in samples if isinstance(s.get("pose_age_s"), (int, float))]
    ranges = []
    for s in samples:
        pose = s.get("pose") or {}
        if isinstance(pose, dict) and "range_m" in pose:
            ranges.append(pose["range_m"])
        for axis in ("x", "y", "z", "yaw", "yaw_rad", "x_m", "y_m", "z_m"):
            if axis in (pose or {}):
                break
    # Collect body pose axes if present
    body_axes = {"x": [], "y": [], "z": [], "yaw": []}
    for s in samples:
        pose = s.get("pose") or {}
        if not isinstance(pose, dict):
            continue
        if "x" in pose or "x_m" in pose:
            body_axes["x"].append(float(pose.get("x", pose.get("x_m"))))
        if "y" in pose or "y_m" in pose:
            body_axes["y"].append(float(pose.get("y", pose.get("y_m"))))
        if "z" in pose or "z_m" in pose:
            body_axes["z"].append(float(pose.get("z", pose.get("z_m"))))
        if "yaw" in pose or "yaw_rad" in pose or "yaw_deg" in pose:
            if "yaw_deg" in pose:
                body_axes["yaw"].append(math.radians(float(pose["yaw_deg"])))
            else:
                body_axes["yaw"].append(float(pose.get("yaw", pose.get("yaw_rad"))))
        if "range_m" in pose:
            ranges.append(float(pose["range_m"]))

    def stats(values):
        if not values:
            return None
        return {
            "n": len(values),
            "mean": statistics.fmean(values),
            "stdev": statistics.pstdev(values) if len(values) > 1 else 0.0,
            "min": min(values),
            "max": max(values),
        }

    result = {
        "target_marker": TARGET,
        "operator_distance_m": 2.0,
        "map_path": str(map_path),
        "map_has_id_24": map_entry is not None,
        "map_entry": map_entry,
        "alignment": alignment,
        "samples": samples,
        "summary": {
            "marker_id_24_stable": marker_ok,
            "valid_pose_stable": valid_ok,
            "pose_age_s": stats(ages),
            "range_m_from_optical": stats(ranges),
            "body_pose": {k: stats(v) for k, v in body_axes.items()},
            "tx_enabled_any": any(s.get("tx_enabled") is True for s in samples),
            "sent_max": max((s.get("sent") or 0) for s in samples),
            "finite_pose_count_last": samples[-1].get("finite_pose_count"),
            "geometry_mode_note": "LEGACY_PLANAR_Z0_YAW_ONLY expected for current Owner",
        },
    }
    body_present = any(body_axes[k] for k in body_axes)
    result["checks"] = {
        "camera_recognizes_id_24": marker_ok,
        "marker_on_current_map": map_entry is not None,
        "valid_pose_stream": valid_ok,
        "coordinates_fresh": bool(ages) and max(ages) < 1.0 and valid_ok,
        "coordinates_stable": bool(ages) and (statistics.pstdev(ages) if len(ages) > 1 else 0) < 0.5,
        "body_xyz_yaw_present": body_present,
        "tx_off_observe_only": not result["summary"]["tx_enabled_any"] and result["summary"]["sent_max"] == 0,
        "alignment_verified": alignment.get("alignment_verified") is True,
        "ready_for_tx_admission": bool(
            marker_ok
            and map_entry is not None
            and valid_ok
            and ages
            and max(ages) < 1.0
            and alignment.get("alignment_verified") is True
            and not result["summary"]["tx_enabled_any"]
        ),
    }
    print(json.dumps(result, indent=2, default=str))
    out = Path("/var/lib/ugv-day44-extnav-svc/marker24-observe.json")
    try:
        out.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    except OSError:
        Path("/tmp/marker24-observe.json").write_text(
            json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
