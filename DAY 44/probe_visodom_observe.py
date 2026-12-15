#!/usr/bin/env python3
"""Observe-only VisOdom readiness probe. No TX, ARM, RELEASE, or Motor Test."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path


def http(path, *, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def main():
    externalnav = None
    alignment = None
    errors = []
    try:
        externalnav = http("/api/externalnav")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"externalnav:{exc}")
    try:
        alignment = http("/api/alignment-status")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"alignment:{exc}")
    try:
        tel = http("/api/telemetry", port=8082)
    except Exception as exc:  # noqa: BLE001
        tel = {"error": str(exc)}
        errors.append(f"telemetry:{exc}")

    pose = None
    if isinstance(externalnav, dict):
        pose = externalnav.get("pose") or externalnav.get("route_pose") or externalnav.get("optical")
    marker = None
    if isinstance(externalnav, dict):
        marker = (
            externalnav.get("marker")
            or externalnav.get("source_marker")
            or (pose or {}).get("source_marker") if isinstance(pose, dict) else None
        )
    result = {
        "tx_enabled": (externalnav or {}).get("tx_enabled") if isinstance(externalnav, dict) else None,
        "externalnav": externalnav,
        "alignment": alignment,
        "telemetry_keys": sorted(tel.keys()) if isinstance(tel, dict) else None,
        "errors": errors,
        "aruco_visible": marker not in (None, "", 0),
        "marker": marker,
        "pose_fresh": bool(
            isinstance(externalnav, dict)
            and (
                externalnav.get("pose_fresh") is True
                or (isinstance(pose, dict) and pose.get("fresh") is True)
            )
        ),
        "alignment_verified": bool(
            isinstance(alignment, dict) and alignment.get("alignment_verified") is True
        ),
    }
    healthy = (
        result["aruco_visible"]
        and result["pose_fresh"]
        and result["alignment_verified"]
        and result["tx_enabled"] is not True
    )
    result["observe_ready_for_tx_admission"] = healthy
    print(json.dumps(result, indent=2, default=str))
    out = Path("/var/lib/ugv-day44-extnav-svc/visodom-observe.json")
    try:
        out.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    except OSError:
        Path("/tmp/visodom-observe.json").write_text(
            json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
        )
    return 0 if not errors or externalnav is not None else 2


if __name__ == "__main__":
    raise SystemExit(main())
