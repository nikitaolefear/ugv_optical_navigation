"""Parse the installed Stage-3 SRC observer and separate ACK, set, and aiding.

Lua `stage3_src_observer.lua` always prefixes `S3SRC1`. The active set is the
next field from `ahrs:get_posvelyaw_source_set()`:
  0 = SRC1, 1 = SRC2, 2 = SRC3.
A label that starts with S3SRC1 is therefore not proof that SRC1 is selected.
COMMAND_ACK ACCEPTED is not proof that the set changed.
Selecting SRC2 is not proof that ExternalNav is being fused.
"""
from __future__ import annotations

import math
import re

S3SRC_RE = re.compile(r'^S3SRC1 ([012]) ([0-9]+)$')
SET_NAMES = {0: 'SRC1', 1: 'SRC2', 2: 'SRC3'}
FRESH_S = 1.5
ORIGIN_RAW = (450000000, 150000000, 0)


def parse_s3src(text):
    if not isinstance(text, str):
        return None
    match = S3SRC_RE.fullmatch(text.strip())
    if match is None:
        return None
    index = int(match.group(1))
    return {
        'observer': 'S3SRC1',
        'index': index,
        'selected': SET_NAMES[index],
        'fc_ms': int(match.group(2)),
        'text': text.strip(),
    }


def latest_source_sample(statustext):
    rows = statustext if isinstance(statustext, list) else []
    latest = None
    for row in rows:
        if not isinstance(row, dict):
            continue
        parsed = parse_s3src(row.get('text'))
        if parsed is None:
            continue
        sample = dict(parsed)
        sample['at'] = row.get('at')
        sample['age_s'] = row.get('age_s')
        latest = sample
    return latest


def source_fresh(sample, now=None, max_age=FRESH_S):
    if not isinstance(sample, dict):
        return False
    age = sample.get('age_s')
    if age is None and now is not None and sample.get('at') is not None:
        try:
            age = float(now) - float(sample['at'])
        except (TypeError, ValueError):
            return False
    try:
        age = float(age)
    except (TypeError, ValueError):
        return False
    return math.isfinite(age) and 0.0 <= age <= max_age


def source_after(sample, since):
    if not isinstance(sample, dict) or since is None:
        return False
    try:
        return float(sample.get('at')) > float(since)
    except (TypeError, ValueError):
        return False


def selected_src2(sample, *, now=None, after=None):
    if not source_fresh(sample, now=now):
        return False
    if after is not None and not source_after(sample, after):
        return False
    return sample.get('index') == 1 and sample.get('selected') == 'SRC2'


def origin_raw_ok(origin):
    if not isinstance(origin, dict):
        return False
    try:
        lat = int(round(float(origin.get('latitude_deg')) * 1e7))
        lon = int(round(float(origin.get('longitude_deg')) * 1e7))
        alt = int(round(float(origin.get('altitude_msl_m')) * 1000))
    except (TypeError, ValueError):
        return False
    return (lat, lon, alt) == ORIGIN_RAW


def home_matches_origin(home, origin):
    if not origin_raw_ok(origin) or not isinstance(home, dict):
        return False
    try:
        return (abs(float(home['latitude_deg']) - float(origin['latitude_deg'])) < 1e-6
                and abs(float(home['longitude_deg']) - float(origin['longitude_deg'])) < 1e-6
                and abs(float(home['altitude_msl_m']) - float(origin['altitude_msl_m'])) < 0.05)
    except (KeyError, TypeError, ValueError):
        return False


def optical_aiding(nav, ekf_flags=None, local_position=None):
    """True only when TX is actually sending and the estimator shows horizontal use.

    Observe-only VALID_POSE is not aiding. ACK and SRC2 selection are not aiding.
    """
    nav = nav if isinstance(nav, dict) else {}
    if nav.get('tx_enabled') is not True or nav.get('tx_fresh') is not True:
        return False
    if type(nav.get('sent')) is not int or nav.get('sent') <= 0:
        return False
    flags_ok = type(ekf_flags) is int and bool(ekf_flags & 16)
    pos_ok = isinstance(local_position, dict) and local_position.get('north_m') is not None
    return flags_ok or pos_ok
