#!/usr/bin/env python3
import hashlib
import json
from pathlib import Path

optical = Path("/var/lib/ugv-day30-4e59f5a/payload/optical")
record = json.loads(Path("/etc/ugv-externalnav/alignment-verified.json").read_text(encoding="utf-8"))
boot = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
print("current_boot", boot)
print("record_boot", record.get("boot_id"))
print("boot_match", record.get("boot_id") == boot)
for name in ("marker_map.json", "camera_calibration_fisheye.npz", "rover_config.json", "pose_transform_2d.py"):
    path = optical / name
    digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    expected = (record.get("sha256") or {}).get(name)
    print(name, "live", digest, "record", expected, "match", digest == expected)
