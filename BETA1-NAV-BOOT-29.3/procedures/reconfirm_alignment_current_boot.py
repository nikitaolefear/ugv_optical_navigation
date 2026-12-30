#!/usr/bin/env python3
"""Reconfirm ExternalNav alignment for the current Pi boot.

Requires root and:
  --apply-approved --physical-home-and-heading-confirmed --geometry-json <path>

Does not change marker map or camera calibration.
Does not copy nav_bench / nav_mission / TX grants from the previous record.
Does not ARM, RELEASE, Motor Test, or enable ExternalNav TX.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
import urllib.request
from pathlib import Path

GRANT = Path("/etc/ugv-externalnav/alignment-verified.json")
OPTICAL = Path("/var/lib/ugv-day30-4e59f5a/payload/optical")
ASSETS = (
    "marker_map.json",
    "camera_calibration_fisheye.npz",
    "rover_config.json",
    "pose_transform_2d.py",
)
BOOT = Path("/proc/sys/kernel/random/boot_id")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def http(path, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def blocked(msg: str) -> None:
    raise SystemExit(f"ALIGNMENT_BLOCKED: {msg}")


def require_root_protected(path: Path) -> None:
    info = path.lstat()
    if path.is_symlink() or info.st_uid != 0 or info.st_mode & 0o022:
        blocked(f"not root-protected: {path}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply-approved", action="store_true", required=True)
    parser.add_argument("--physical-home-and-heading-confirmed", action="store_true", required=True)
    parser.add_argument("--geometry-json", required=True)
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    args = parser.parse_args(argv)

    if os.geteuid() != 0:
        blocked("root required")
    if not args.apply_approved or not args.physical_home_and_heading_confirmed:
        blocked("explicit physical confirmation flags required")
    if not args.i_have_live_admission:
        blocked("live admission required")

    geometry = json.loads(Path(args.geometry_json).read_text(encoding="utf-8"))
    if geometry.get("geometry_ok_for_alignment") is not True:
        blocked("geometry_ok_for_alignment is not true")
    if geometry.get("target_marker") != 24:
        blocked("geometry target is not marker 24")

    require_root_protected(GRANT.parent)
    require_root_protected(GRANT)
    previous = json.loads(GRANT.read_text(encoding="utf-8"))
    boot = BOOT.read_text(encoding="ascii").strip()
    if not boot:
        blocked("boot id unreadable")

    digests = {}
    for name in ASSETS:
        path = OPTICAL / name
        if not path.is_file():
            blocked(f"missing asset {name}")
        digests[name] = sha256(path)
        old = (previous.get("sha256") or {}).get(name)
        if old is not None and old != digests[name]:
            blocked(f"asset hash changed vs previous record: {name}")

    # Live observe still healthy.
    nav = http("/api/externalnav")
    align = http("/api/alignment-status")
    if nav.get("marker") != 24 or nav.get("reason") != "VALID_POSE" or nav.get("pose_fresh") is not True:
        blocked(f"live optical not healthy: {nav.get('reason')}")
    if nav.get("tx_enabled") is True:
        blocked("TX unexpectedly enabled")

    summary = geometry.get("summary") or {}
    evidence = {
        "paired_observations": int((summary.get("body_x_frd") or {}).get("n") or 0),
        "observed_markers": [24],
        "median_optical_ned_m": [
            float((summary.get("body_x_frd") or {}).get("mean")),
            float((summary.get("body_y_frd") or {}).get("mean")),
        ],
        "median_body_yaw_deg": float((summary.get("body_yaw_deg") or {}).get("mean")),
        "rover_front_to_marker_m": float((summary.get("rover_front_to_marker_m") or {}).get("mean")),
        "optical_range_m": float((summary.get("optical_range_m") or {}).get("mean")),
        "current_physical_home_and_heading_confirmed": True,
        "verified_ekf_fusion": False,
        "source_geometry_json": str(Path(args.geometry_json)),
        "previous_boot_id": previous.get("boot_id"),
        "alignment_status_before": align,
    }
    # Intentionally omit nav_bench / nav_mission / TX grants.
    record = {
        "state": "BOOTSTRAP_ALIGNMENT_CONFIRMED",
        "boot_id": boot,
        "sha256": digests,
        "camera_mount_verified": True,
        "mapped_markers_verified": True,
        "evidence": evidence,
    }

    backup_root = Path(tempfile.mkdtemp(prefix="ugv-day44-alignment.", dir="/var/backups"))
    shutil.copy2(GRANT, backup_root / "previous-alignment.json")
    (backup_root / "geometry.json").write_text(
        json.dumps(geometry, indent=2) + "\n", encoding="utf-8")
    (backup_root / "new-alignment.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8")

    staged = Path(tempfile.mkstemp(prefix="alignment-verified.", dir=str(GRANT.parent))[1])
    try:
        staged.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        os.chown(staged, 0, 0)
        os.chmod(staged, 0o644)
        # Refuse if world-writable bits somehow appear.
        if staged.stat().st_mode & 0o022:
            blocked("staged file is group/world writable")
        os.replace(staged, GRANT)
        staged = None
    finally:
        if staged is not None and staged.exists():
            staged.unlink()

    # Re-read through Owner API after short settle is caller's job; verify file side here.
    written = json.loads(GRANT.read_text(encoding="utf-8"))
    if written.get("boot_id") != boot:
        blocked("write did not stick")
    if any(k in written for k in ("nav_bench", "nav_mission", "externalnav_tx")):
        blocked("unverified grants present")

    # Prefer Owner HTTP status (no pymavlink import required in system python).
    status = http("/api/alignment-status")
    nav = http("/api/externalnav")
    reason = status.get("reason")
    result = {
        "state": "ALIGNMENT_RECONFIRMED",
        "boot_id": boot,
        "reason": reason,
        "alignment_verified": status.get("alignment_verified") is True,
        "nav_alignment_verified": nav.get("alignment_verified") is True,
        "backup": str(backup_root),
        "grant": str(GRANT),
        "copied_unverified_grants": False,
        "map_or_calibration_changed": False,
        "tx_enabled": nav.get("tx_enabled") is True,
        "sent": nav.get("sent"),
    }
    (backup_root / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["alignment_verified"] and reason == "VERIFIED" and not result["tx_enabled"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
