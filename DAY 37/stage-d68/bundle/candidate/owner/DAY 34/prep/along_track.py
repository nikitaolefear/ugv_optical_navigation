"""Along-track measure reused from DAY 30 manual-2m analyze_manual_2m.

Not a new coordinate adapter: same projection as optical 2 m acceptance
(along = (p - p0) · axis, axis from checkpoint 0 → end).
"""
from __future__ import annotations

import math
from typing import Mapping, Sequence


def axis_from_endpoints(p0: Mapping[str, float], p_end: Mapping[str, float]):
    dx = float(p_end['x']) - float(p0['x'])
    dy = float(p_end['y']) - float(p0['y'])
    length = math.hypot(dx, dy)
    if length <= 1e-6:
        return None
    return (dx / length, dy / length)


def along_of(pose: Mapping[str, float], p0: Mapping[str, float], axis: Sequence[float]) -> float:
    """Metres along the measured section axis (existing optical convention)."""
    return (float(pose['x']) - float(p0['x'])) * axis[0] + (float(pose['y']) - float(p0['y'])) * axis[1]


def yaw_rad_from_deg(yaw_deg: float) -> float:
    return math.radians(float(yaw_deg))
