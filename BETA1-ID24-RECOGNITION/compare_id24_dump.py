#!/usr/bin/env python3
"""Offline comparison of dumped ID24 frames. Does not open the camera."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main():
    dump_dir = Path(sys.argv[1] if len(sys.argv) > 1 else "/var/tmp/ugv-beta1-id24-frames")
    summary = json.loads((dump_dir / "dump.json").read_text(encoding="utf-8"))
    records = summary.get("records") or []
    print("FRAMES", len(records))
    names = ("default", "adaptive_win_53", "clahe_default")
    for name in names:
        hits = sum(1 for row in records if (row.get("candidates") or {}).get(name, {}).get("id24") is True)
        print("CANDIDATE", name, "id24_hits", hits, "/", len(records))
    absent = [row for row in records if row.get("id24_detected") is not True]
    print("PRODUCTION_ABSENT", len(absent))
    if absent:
        recovered = {
            name: sum(1 for row in absent if (row.get("candidates") or {}).get(name, {}).get("id24") is True)
            for name in names
        }
        print("RECOVERED_FROM_ABSENT", json.dumps(recovered, sort_keys=True))
    means = [row.get("gray_mean") for row in records if type(row.get("gray_mean")) in (int, float)]
    sharps = [row.get("sharpness_laplacian_var") for row in records
              if type(row.get("sharpness_laplacian_var")) in (int, float)]
    if means:
        print("GRAY_MEAN min/max", min(means), max(means))
    if sharps:
        print("SHARPNESS min/max", min(sharps), max(sharps))
    sides = [row.get("id24_sides", {}).get("min_side_px") for row in records
             if isinstance(row.get("id24_sides"), dict)]
    sides = [v for v in sides if type(v) in (int, float)]
    if sides:
        print("ID24_MIN_SIDE_PX min/max", min(sides), max(sides))


if __name__ == "__main__":
    main()
