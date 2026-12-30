#!/usr/bin/env python3
"""Cold-boot alignment confirmation.

After reboot the previous alignment record is invalid by design
(RECORD_BOOT_MISMATCH). This wrapper never writes alignment_verified
unless the existing DAY-44 geometry procedure succeeds and the operator
supplies every explicit confirmation flag.

Default is observe-only. Fresh ID24 pose is not geometry confirmation.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def get(url):
    with urllib.request.urlopen(url, timeout=3) as resp:
        return json.load(resp)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply-approved", action="store_true")
    parser.add_argument("--physical-home-and-heading-confirmed", action="store_true")
    parser.add_argument("--i-have-live-admission", action="store_true")
    parser.add_argument("--dry-run", action="store_true", default=False)
    args = parser.parse_args(argv)

    align = get("http://127.0.0.1:8084/api/alignment-status")
    nav = get("http://127.0.0.1:8084/api/externalnav")
    report = {
        "alignment_verified": align.get("alignment_verified") is True,
        "alignment_reason": align.get("reason"),
        "marker": nav.get("marker"),
        "pose_fresh": nav.get("pose_fresh"),
        "tx_enabled": nav.get("tx_enabled"),
        "sent": nav.get("sent"),
        "wrote_alignment": False,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))

    if align.get("alignment_verified") is True and align.get("reason") == "VERIFIED":
        print("ALIGNMENT_ALREADY_VERIFIED")
        return 0
    if nav.get("tx_enabled") is True:
        print("ALIGNMENT_BLOCKED TX enabled", file=sys.stderr)
        return 2

    admitted = (
        args.apply_approved
        and args.physical_home_and_heading_confirmed
        and args.i_have_live_admission
        and not args.dry_run
    )
    if not admitted:
        print("AWAITING_PHYSICAL_CONFIRMATION")
        print("alignment_verified remains false until confirmed geometry")
        return 0

    reconfirm = HERE / "reconfirm_alignment_after_reboot.py"
    return subprocess.call([
        sys.executable,
        str(reconfirm),
        "--apply-approved",
        "--physical-home-and-heading-confirmed",
        "--i-have-live-admission",
    ])


if __name__ == "__main__":
    raise SystemExit(main())
