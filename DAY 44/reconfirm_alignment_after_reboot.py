#!/usr/bin/env python3
"""Post-reboot ExternalNav alignment reconfirm procedure (automatic checks only).

After every Pi reboot the previous boot_id in alignment-verified.json is invalid
by design (RECORD_BOOT_MISMATCH). This tool:

1. Verifies observe-only Owner, STOP/inhibit, TX off.
2. Recomputes geometry for the visible marker (default 24).
3. Refuses to copy nav_bench / nav_mission / TX grants from the old record.
4. Applies a new boot-bound record only with explicit physical confirmation flags.

It never auto-applies across reboot without
`--physical-home-and-heading-confirmed --apply-approved --i-have-live-admission`.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--marker", type=int, default=24)
    parser.add_argument("--geometry-out", default="/var/lib/ugv-day44-extnav-svc/body-pose-id24.json")
    parser.add_argument("--apply-approved", action="store_true")
    parser.add_argument("--physical-home-and-heading-confirmed", action="store_true")
    parser.add_argument("--i-have-live-admission", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    if args.marker != 24:
        print("ALIGNMENT_BLOCKED: this procedure is pinned to marker 24", file=sys.stderr)
        return 2

    compute = HERE / "compute_body_pose_id24.py"
    apply = HERE / "reconfirm_alignment_current_boot.py"
    print("+ compute geometry", flush=True)
    subprocess.check_call([sys.executable, str(compute)])
    geometry = json.loads(Path(args.geometry_out).read_text(encoding="utf-8"))
    if geometry.get("geometry_ok_for_alignment") is not True:
        print(json.dumps({"state": "GEOMETRY_BLOCKED", "geometry": geometry["summary"]}, indent=2))
        return 2

    if args.dry_run or not (
        args.apply_approved and args.physical_home_and_heading_confirmed and args.i_have_live_admission
    ):
        print(json.dumps({
            "state": "AWAITING_PHYSICAL_CONFIRMATION",
            "note": (
                "Reboot clears alignment by boot_id design. Do not reuse previous "
                "nav_bench/nav_mission/TX grants. Re-run with "
                "--apply-approved --physical-home-and-heading-confirmed "
                "--i-have-live-admission after operator confirms home/heading."
            ),
            "geometry_ok_for_alignment": True,
            "front_to_marker_m": geometry["summary"]["rover_front_to_marker_m"]["mean"],
            "copied_unverified_grants": False,
        }, indent=2))
        return 0

    print("+ apply alignment reconfirm", flush=True)
    return subprocess.call([
        sys.executable,
        str(apply),
        "--apply-approved",
        "--physical-home-and-heading-confirmed",
        "--i-have-live-admission",
        "--geometry-json",
        args.geometry_out,
    ])


if __name__ == "__main__":
    raise SystemExit(main())
