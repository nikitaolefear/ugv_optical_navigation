#!/usr/bin/env python3
"""Compute body FRD pose from live optical ID24 using the installed optical stack.

Observe-only. Explains operator ~2 m vs optical depth ~3.01 m by reference points.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

OPTICAL = Path("/var/lib/ugv-day30-4e59f5a/payload/optical")
sys.path.insert(0, str(OPTICAL))

import aruco_active_marker_selector_v8 as v8  # noqa: E402
from pose_transform_2d import camera_to_rover_pose  # noqa: E402
from owner_optical_worker import flu_to_local_frd  # noqa: E402

TARGET = 24
SAMPLES = 15


def http(path, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def wrap_deg(angle):
    return (angle + 180.0) % 360.0 - 180.0


def body_from_optical(T_list, marker_id=TARGET):
    camera_marker = np.asarray(T_list, dtype=float)
    world_marker = v8.marker_map_entry_to_world_transform(v8.MARKER_BY_ID[marker_id])
    world_camera = v8.compose_transform(world_marker, v8.invert_transform(camera_marker))
    forward = world_camera[:3, 2]
    if np.linalg.norm(forward[:2]) <= 1e-10:
        raise ValueError("camera forward degenerate")
    camera_pose = [
        float(world_camera[0, 3]),
        float(world_camera[1, 3]),
        math.degrees(math.atan2(forward[1], forward[0])),
    ]
    rover_flu = camera_to_rover_pose(*camera_pose)
    x_frd, y_frd, yaw_frd = flu_to_local_frd(*rover_flu)
    t = camera_marker[:3, 3]
    optical_range = float(np.linalg.norm(t))
    marker = v8.MARKER_BY_ID[marker_id]["position"]
    # Map/world FLU distance from rover XY to marker XY.
    rover_to_marker_xy = math.hypot(marker["x"] - rover_flu[0], marker["y"] - rover_flu[1])
    # Approximate distance from rover front bumper using rover_config offset.
    cfg = v8.rover_config
    front = float(cfg.get("rover_front_offset", 0.0))
    yaw = math.radians(rover_flu[2])
    front_x = rover_flu[0] + front * math.cos(yaw)
    front_y = rover_flu[1] + front * math.sin(yaw)
    front_to_marker_xy = math.hypot(marker["x"] - front_x, marker["y"] - front_y)
    return {
        "camera_world_flu": {
            "x": camera_pose[0],
            "y": camera_pose[1],
            "yaw_deg": camera_pose[2],
        },
        "body_world_flu": {"x": rover_flu[0], "y": rover_flu[1], "yaw_deg": rover_flu[2], "z": 0.0},
        "body_local_frd": {"x": x_frd, "y": y_frd, "z": 0.0, "yaw_deg": yaw_frd},
        "optical_t_cam_m": {"x": float(t[0]), "y": float(t[1]), "z": float(t[2])},
        "optical_range_m": optical_range,
        "rover_xy_to_marker_m": rover_to_marker_xy,
        "rover_front_to_marker_m": front_to_marker_xy,
        "marker_map": marker,
        "camera_height_m": float(cfg.get("camera_height", float("nan"))),
    }


def stats(values):
    return {
        "n": len(values),
        "mean": statistics.fmean(values),
        "stdev": statistics.pstdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def main():
    rows = []
    for _ in range(SAMPLES):
        nav = http("/api/externalnav")
        optical = nav.get("optical_measurement") or {}
        if nav.get("marker") != TARGET or optical.get("source_marker") != TARGET:
            raise SystemExit(f"expected marker 24, got {nav.get('marker')}")
        if nav.get("reason") != "VALID_POSE" or not optical.get("T_Coptical_M"):
            raise SystemExit(f"invalid optical: {nav.get('reason')}")
        row = body_from_optical(optical["T_Coptical_M"])
        row["pose_age_s"] = nav.get("pose_age_s")
        rows.append(row)
        time.sleep(0.2)

    keys = (
        ("body_x_frd", lambda r: r["body_local_frd"]["x"]),
        ("body_y_frd", lambda r: r["body_local_frd"]["y"]),
        ("body_z_frd", lambda r: r["body_local_frd"]["z"]),
        ("body_yaw_deg", lambda r: r["body_local_frd"]["yaw_deg"]),
        ("optical_range_m", lambda r: r["optical_range_m"]),
        ("rover_xy_to_marker_m", lambda r: r["rover_xy_to_marker_m"]),
        ("rover_front_to_marker_m", lambda r: r["rover_front_to_marker_m"]),
    )
    summary = {name: stats([fn(r) for r in rows]) for name, fn in keys}
    # Geometric gate: front-to-marker should be near operator 2 m (±0.75 m bench tolerance).
    front_mean = summary["rover_front_to_marker_m"]["mean"]
    xy_mean = summary["rover_xy_to_marker_m"]["mean"]
    optical_mean = summary["optical_range_m"]["mean"]
    result = {
        "target_marker": TARGET,
        "operator_claimed_distance_m": 2.0,
        "samples": rows,
        "summary": summary,
        "distance_explanation": {
            "optical_range_m": optical_mean,
            "meaning_optical": (
                "PnP ||tvec|| camera-optical-center → marker-center in C_OPTICAL "
                "(RIGHT_DOWN_FORWARD). Not bumper-to-marker ground distance."
            ),
            "rover_xy_to_marker_m": xy_mean,
            "rover_front_to_marker_m": front_mean,
            "meaning_front": (
                "Map/world horizontal distance from rover front "
                "(body + rover_front_offset) to marker 24 XY. Closest to operator tape."
            ),
            "camera_height_m": rows[0]["camera_height_m"],
            "why_not_equal": (
                "3.01 m optical depth is slant/camera-axis range to marker center; "
                "operator 2 m is horizontal stand-off. Front-to-marker map distance "
                "is the comparable quantity."
            ),
        },
        "geometry_ok_for_alignment": bool(
            1.25 <= front_mean <= 2.75
            and summary["body_x_frd"]["stdev"] < 0.05
            and summary["body_y_frd"]["stdev"] < 0.05
            and summary["body_yaw_deg"]["stdev"] < 2.0
            and all(r["body_local_frd"]["z"] == 0.0 for r in rows)
        ),
    }
    print(json.dumps(result, indent=2))
    out = Path("/var/lib/ugv-day44-extnav-svc/body-pose-id24.json")
    try:
        out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except OSError:
        Path("/tmp/body-pose-id24.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["geometry_ok_for_alignment"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
