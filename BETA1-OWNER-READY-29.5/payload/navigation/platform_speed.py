"""Longitudinal platform speed and VESC stop evidence.

Unknown speed is not zero. Optical pose freshness is not a speed sample.
VESC RPM is an additional stop check, not the platform speed itself.
"""
from __future__ import annotations

import math

STOP_SPEED_M_S = 0.02
SPEED_MAX_AGE_S = 0.5
DWELL_S = 0.6
OPTICAL_DT_MIN_S = 0.02
OPTICAL_DT_MAX_S = 0.30
RPM_STOP_ABS = 1.0
UNAVAILABLE = "НЕДОСТУПНО"


def finite_number(value):
    if value is None or isinstance(value, bool) or value == UNAVAILABLE:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _fresh_age(row, now, max_age):
    if not isinstance(row, dict):
        return False
    age = finite_number(row.get("age_s"))
    if age is None and now is not None:
        stamp = finite_number(row.get("at"))
        if stamp is None:
            return False
        age = float(now) - stamp
    if age is None:
        return False
    return 0.0 <= age <= max_age


def speed_from_local_position(local_position, now=None):
    if not _fresh_age(local_position, now, SPEED_MAX_AGE_S):
        return None
    vn = finite_number(local_position.get("vn_mps"))
    ve = finite_number(local_position.get("ve_mps"))
    if vn is None or ve is None:
        return None
    return math.hypot(vn, ve)


def speed_from_optical(samples):
    rows = list(samples or ())
    if len(rows) < 2:
        return None
    previous, current = rows[-2], rows[-1]
    try:
        dt = float(current.acquired_at) - float(previous.acquired_at)
        dx = float(current.x_m) - float(previous.x_m)
        dy = float(current.y_m) - float(previous.y_m)
    except (AttributeError, TypeError, ValueError):
        return None
    if not (OPTICAL_DT_MIN_S <= dt <= OPTICAL_DT_MAX_S):
        return None
    if not all(math.isfinite(v) for v in (dx, dy, dt)):
        return None
    return math.hypot(dx, dy) / dt


def longitudinal_speed(*, local_position=None, optical_samples=None, now=None):
    speed = speed_from_local_position(local_position, now=now)
    source = "LOCAL_POSITION_NED" if speed is not None else None
    if speed is None:
        speed = speed_from_optical(optical_samples)
        source = "OPTICAL_DELTA" if speed is not None else None
    return {
        "speed_m_s": speed,
        "source": source,
        "known": speed is not None,
        "unknown_is_zero": False,
    }


def speed_stop_ok(speed):
    number = finite_number(speed)
    return number is not None and abs(number) <= STOP_SPEED_M_S


def speed_dwell_ok(samples, now, *, dwell_s=DWELL_S, after=None):
    rows = [
        (stamp, speed)
        for stamp, speed in (samples or ())
        if finite_number(stamp) is not None
        and (after is None or stamp > after)
        and now - stamp <= max(dwell_s + 0.4, 1.0)
    ]
    if len(rows) < 2:
        return False
    if rows[-1][0] - rows[0][0] < dwell_s:
        return False
    return all(speed_stop_ok(speed) for _, speed in rows)


def _drive_stopped(row):
    if not isinstance(row, dict):
        return False
    if row.get("state") != "FRESH":
        return False
    rpm = finite_number(row.get("rpm"))
    fault = finite_number(row.get("fault_code"))
    if rpm is None or fault is None:
        return False
    return abs(rpm) <= RPM_STOP_ABS and int(fault) == 0


def vesc_drives_stopped(vesc):
    vesc = vesc if isinstance(vesc, dict) else {}
    return _drive_stopped(vesc.get("left")) and _drive_stopped(vesc.get("right"))


def vesc_rtdata_ready(vesc):
    return vesc_drives_stopped(vesc)
