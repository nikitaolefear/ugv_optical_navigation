#!/usr/bin/env python3
"""30-second observe-only ExternalNav diagnostic. Reads GET /api/externalnav only."""
from __future__ import annotations

import json
import time
import urllib.request

URL = "http://127.0.0.1:8084/api/externalnav"
DURATION_S = 30.0
INTERVAL_S = 1.0
KEYS = (
    "tx_enabled",
    "sent",
    "reason",
    "pose_fresh",
    "pose_age_s",
    "marker",
    "last_reject_reason",
    "diag_frames_processed",
    "diag_id24_detected",
    "diag_marker_absent",
    "diag_pnp_failed",
    "diag_geometry_rejected",
    "diag_timestamp_invalid",
    "diag_other_rejected",
    "diag_poses_accepted",
    "diag_processing_fps",
    "diag_valid_pose_hz",
    "diag_valid_pose_interval_s_last",
    "diag_valid_pose_interval_s_mean",
    "diag_valid_pose_interval_s_min",
    "diag_valid_pose_interval_s_max",
)


def read_nav():
    with urllib.request.urlopen(URL, timeout=2) as resp:
        return json.load(resp)


def main():
    started = time.monotonic()
    samples = 0
    fresh = 0
    last = None
    print("EXTERNALNAV_DIAG_30S_START observe-only tx_expected=false")
    while time.monotonic() - started < DURATION_S:
        try:
            last = read_nav()
        except Exception as exc:
            print(f"t={time.monotonic() - started:5.1f}s ERROR {type(exc).__name__}: {exc}")
            time.sleep(INTERVAL_S)
            continue
        samples += 1
        if last.get("pose_fresh") is True:
            fresh += 1
        fields = " ".join(f"{key}={last.get(key)}" for key in KEYS)
        print(f"t={time.monotonic() - started:5.1f}s {fields}")
        time.sleep(INTERVAL_S)
    print("EXTERNALNAV_DIAG_30S_END")
    print(f"samples={samples} pose_fresh_true={fresh}/{samples}")
    if last is None:
        raise SystemExit("NO_API_SAMPLE")
    missing = [key for key in KEYS if key.startswith("diag_") and key not in last]
    if missing:
        raise SystemExit("DIAGNOSTIC_FIELDS_MISSING " + ",".join(missing))
    if last.get("tx_enabled") is not False or last.get("sent") not in (0, None):
        raise SystemExit("TX_NOT_OFF")
    print("COUNTERS", json.dumps({key: last.get(key) for key in KEYS}, ensure_ascii=False))


if __name__ == "__main__":
    main()
