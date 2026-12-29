"""Статуси АКБ і VESC лише з відповідного джерела кадру Owner.

Напруга або струм VESC не підставляються замість невідомої АКБ.
Наявність коду Backend не є підтвердженим LIVE-розгортанням.
"""
from __future__ import annotations

UNKNOWN = "UNKNOWN"
STALE = "STALE"
OK = "OK"
FAULT = "FAULT"
IDLE = "IDLE"
ACTIVE = "ACTIVE"
TTL_MS = 500

BATTERY_KEYS = ("voltage_v", "current_a", "power_w", "soc_pct", "temp_c", "fault")
VESC_KEYS = ("voltage_v", "duty", "rpm", "motor_a", "battery_a", "temp_c", "fault")


def _number(value):
    return type(value) in (int, float) and abs(value) < 1e100


def _fresh(item, frame_fresh):
    if not item:
        return False
    age = item.get("age_ms")
    return (frame_fresh and item.get("fresh") is True and _number(age)
            and 0 <= age <= TTL_MS)


def bms_view(item, frame_fresh):
    """Project a physical provider sample without selecting it as pack voltage."""
    fields = ("voltage_v", "current_a", "soc_pct", "temp_c", "power_w", "remaining_capacity_ah")
    result = dict.fromkeys(fields)
    result.update(status=UNKNOWN, transport=None, age_ms=None, fresh=False, physical=False)
    if not isinstance(item, dict) or item.get("transport") not in ("CAN", "BLUETOOTH") or item.get("physical") is not True:
        return result
    result["transport"] = item["transport"]
    result["physical"] = True
    result["age_ms"] = item.get("age_ms")
    if not _fresh(item, frame_fresh):
        result["status"] = STALE
        return result
    for key in fields:
        value = item.get(key)
        if (_number(value) and (key != "voltage_v" or value > 0)
                and (key != "soc_pct" or 0 <= value <= 100)
                and (key != "remaining_capacity_ah" or value >= 0)):
            result[key] = value
    if any(result[key] is not None for key in fields):
        result.update(status="FRESH", fresh=True)
    return result


def _copy(item, keys):
    if not item:
        return {}
    return {key: item[key] for key in keys if key in item}


def battery_status(item, frame_fresh):
    if not item:
        return UNKNOWN
    if not _fresh(item, frame_fresh):
        return STALE
    fault = item.get("fault")
    if type(fault) is int and fault != 0:
        return FAULT
    if not any(_number(item.get(key)) for key in ("voltage_v", "soc_pct", "current_a", "power_w")):
        return UNKNOWN
    return OK


def vesc_status(item, frame_fresh):
    if not item:
        return UNKNOWN
    if not _fresh(item, frame_fresh):
        return STALE
    fault = item.get("fault")
    if type(fault) is int and fault != 0:
        return FAULT
    rpm, duty = item.get("rpm"), item.get("duty")
    rpm_ok, duty_ok = _number(rpm), _number(duty)
    moving = (rpm_ok and rpm != 0) or (duty_ok and duty != 0)
    stopped = (rpm_ok or duty_ok) and (not rpm_ok or rpm == 0) and (not duty_ok or duty == 0)
    measured = moving or stopped or any(
        _number(item.get(key)) for key in ("voltage_v", "motor_a", "battery_a", "temp_c")
    ) or (type(fault) is int and fault == 0)
    if not measured:
        return UNKNOWN
    if moving:
        return ACTIVE
    if stopped:
        return IDLE
    return OK


def _source_view(name, item, status, keys):
    view = dict(status=status, live_confirmed=False, source_name=name)
    if not item:
        view.update(fresh=False, age_ms=None)
        return view
    view.update(_copy(item, keys))
    view["fresh"] = item.get("fresh") is True
    view["age_ms"] = item.get("age_ms")
    if type(item.get("source")) is str:
        view["source"] = item["source"]
    if item.get("demo") is True:
        view["demo"] = True
    return view


def project_power(data, frame_fresh):
    """Build independent battery / vesc_c / vesc_d views. No cross-source fill."""
    data = data if isinstance(data, dict) else {}
    battery = data.get("battery") if isinstance(data.get("battery"), dict) else None
    vesc_c = data.get("vesc_c") if isinstance(data.get("vesc_c"), dict) else None
    vesc_d = data.get("vesc_d") if isinstance(data.get("vesc_d"), dict) else None
    return dict(
        battery=_source_view("battery", battery, battery_status(battery, frame_fresh), BATTERY_KEYS),
        vesc_c=_source_view("vesc_c", vesc_c, vesc_status(vesc_c, frame_fresh), VESC_KEYS),
        vesc_d=_source_view("vesc_d", vesc_d, vesc_status(vesc_d, frame_fresh), VESC_KEYS),
    )


def deployment_view(transport="DEMO"):
    readonly = transport == "LIVE_READONLY"
    return dict(
        transport=transport,
        backend_code_present=True,
        live_owner_connected=readonly,
        live_confirmed=False,
        live_drive_deployed=False,
        readonly=readonly,
        commands_blocked=readonly,
    )


def attach_status(data, frame_fresh):
    """Keep existing Frontend fields; add status only on sources that arrived."""
    data = dict(data or {})
    power = project_power(data, frame_fresh)
    for name in ("battery", "vesc_c", "vesc_d"):
        if name in data and isinstance(data[name], dict):
            data[name] = dict(data[name], status=power[name]["status"])
    return data, power
