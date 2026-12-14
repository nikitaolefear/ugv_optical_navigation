"""HMI-only mapping for VESC RTData tablet display.

Does not open serial, does not command motors, does not change Owner/Lua.
Uses already-published vesc_rtdata fields from /api/telemetry.
"""
from __future__ import annotations

import math

UNAVAILABLE = "НЕДОСТУПНО"

# Command clamp used by production cutoff; HMI highlights measured exceedance.
DUTY_CLAMP = 0.02

# Conservative idle thresholds for drive_status.
# Stationary only when both RPM and duty look idle; otherwise traction-active.
RPM_IDLE_ABS = 30.0
DUTY_IDLE_ABS = 0.005

DRIVE_STATUS_UNAVAILABLE = "Телеметрія недоступна"
DRIVE_STATUS_FAULT = "Помилка"
DRIVE_STATUS_IDLE = "Нерухомий"
DRIVE_STATUS_TRACTION = "Тяга активна"

DRIVE_STATUS_CODES = {
    DRIVE_STATUS_UNAVAILABLE: "telemetry_unavailable",
    DRIVE_STATUS_FAULT: "fault",
    DRIVE_STATUS_IDLE: "idle",
    DRIVE_STATUS_TRACTION: "traction_active",
}


def _finite_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def duty_to_percent(duty):
    if not _finite_number(duty):
        return None
    return float(duty) * 100.0


def duty_exceeds_clamp(duty, clamp=DUTY_CLAMP):
    if not _finite_number(duty):
        return False
    return abs(float(duty)) > float(clamp)


def freshness_label(item):
    if not isinstance(item, dict):
        return UNAVAILABLE
    state = item.get("state")
    age = item.get("age_s")
    if state == "FRESH" and _finite_number(age):
        return f"Свіжа ({float(age):.1f} с)"
    if state == "FRESH":
        return "Свіжа"
    if state == "STALE" and _finite_number(age):
        return f"Застаріла ({float(age):.1f} с)"
    if state == "STALE":
        return "Застаріла"
    if state == UNAVAILABLE:
        return UNAVAILABLE
    return UNAVAILABLE


def drive_status(item):
    """Conservative operator status from published RTData fields.

    Priority:
    1. missing / not FRESH / required fields unavailable → Телеметрія недоступна
    2. fault_code != 0 → Помилка
    3. |rpm| < RPM_IDLE_ABS and |duty| <= DUTY_IDLE_ABS → Нерухомий
    4. otherwise → Тяга активна
    """
    if not isinstance(item, dict):
        return DRIVE_STATUS_UNAVAILABLE
    if item.get("state") != "FRESH":
        return DRIVE_STATUS_UNAVAILABLE

    duty = item.get("duty")
    rpm = item.get("rpm")
    fault = item.get("fault_code")
    if duty == UNAVAILABLE or rpm == UNAVAILABLE or fault == UNAVAILABLE:
        return DRIVE_STATUS_UNAVAILABLE
    if not _finite_number(duty) or not _finite_number(rpm):
        return DRIVE_STATUS_UNAVAILABLE
    if not _finite_number(fault):
        return DRIVE_STATUS_UNAVAILABLE
    if int(fault) != 0:
        return DRIVE_STATUS_FAULT
    if abs(float(rpm)) < RPM_IDLE_ABS and abs(float(duty)) <= DUTY_IDLE_ABS:
        return DRIVE_STATUS_IDLE
    return DRIVE_STATUS_TRACTION


def enrich_drive(item):
    """Add tablet display fields without mutating Owner ownership semantics."""
    if not isinstance(item, dict):
        return dict(
            state=UNAVAILABLE,
            drive_status=DRIVE_STATUS_UNAVAILABLE,
            drive_status_code="telemetry_unavailable",
            duty_pct=None,
            duty_exceeds_clamp=False,
            freshness=UNAVAILABLE,
        )
    out = dict(item)
    duty = out.get("duty")
    pct = duty_to_percent(duty) if duty != UNAVAILABLE else None
    status = drive_status(out)
    out["duty_pct"] = None if pct is None else round(pct, 3)
    out["duty_exceeds_clamp"] = duty_exceeds_clamp(duty) if duty != UNAVAILABLE else False
    out["drive_status"] = status
    out["drive_status_code"] = DRIVE_STATUS_CODES[status]
    out["freshness"] = freshness_label(out)
    out["duty_clamp"] = DUTY_CLAMP
    out["rpm_idle_abs"] = RPM_IDLE_ABS
    out["duty_idle_abs"] = DUTY_IDLE_ABS
    return out


def enrich_rtdata_snapshot(rtdata):
    if not isinstance(rtdata, dict):
        return rtdata
    out = dict(rtdata)
    for side in ("left", "right"):
        if side in out:
            out[side] = enrich_drive(out.get(side))
    out["hmi_display"] = dict(
        duty_clamp=DUTY_CLAMP,
        rpm_idle_abs=RPM_IDLE_ABS,
        duty_idle_abs=DUTY_IDLE_ABS,
        source="vesc_hmi_display",
        owner_untouched=True,
        lua_untouched=True,
    )
    return out
