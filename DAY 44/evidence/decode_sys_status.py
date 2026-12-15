#!/usr/bin/env python3
"""Decode MAV_SYS_STATUS sensor bitmasks from owner-diagnostics."""
from __future__ import annotations

import json
import urllib.request

# Common MAV_SYS_STATUS_SENSOR bits (ArduPilot / common.xml subset)
BITS = {
    0: "3D_GYRO",
    1: "3D_ACCEL",
    2: "3D_MAG",
    3: "ABSOLUTE_PRESSURE",
    4: "DIFFERENTIAL_PRESSURE",
    5: "GPS",
    6: "OPTICAL_FLOW",
    7: "VISION_POSITION",
    8: "LASER_POSITION",
    9: "EXTERNAL_GROUND_TRUTH",
    10: "ANGULAR_RATE_CONTROL",
    11: "ATTITUDE_STABILIZATION",
    12: "YAW_POSITION",
    13: "Z_ALTITUDE_CONTROL",
    14: "XY_POSITION_CONTROL",
    15: "MOTOR_OUTPUTS",
    16: "RC_RECEIVER",
    17: "3D_GYRO2",
    18: "3D_ACCEL2",
    19: "3D_MAG2",
    20: "GEOFENCE",
    21: "AHRS",
    22: "TERRAIN",
    23: "REVERSE_MOTOR",
    24: "LOGGING",
    25: "BATTERY",
    26: "PROXIMITY",
    27: "SATCOM",
    28: "PREARM_CHECK",
    29: "OBSTACLE_AVOIDANCE",
    30: "PROPULSION",
    31: "EXTENSION",
}


def flags(mask: int):
    return [BITS[i] for i in range(32) if mask & (1 << i)]


def main():
    with urllib.request.urlopen("http://127.0.0.1:8084/api/owner-diagnostics", timeout=5) as r:
        diag = json.load(r)
    ss = diag.get("sys_status") or {}
    present = int(ss.get("present") or 0)
    enabled = int(ss.get("enabled") or 0)
    health = int(ss.get("health") or 0)
    unhealthy = present & ~health
    prearm_bit = bool(health & (1 << 28))
    out = {
        "present": flags(present),
        "enabled": flags(enabled),
        "healthy": flags(health),
        "unhealthy": flags(unhealthy),
        "prearm_check_healthy": prearm_bit,
        "raw": ss,
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
