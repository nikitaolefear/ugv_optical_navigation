"""Map DAY30–44 Owner HTTP snapshots to a Beta 1.0 LIVE_READONLY frame.

Unknown values stay unknown. VESC voltage never fills battery. PWM is not
mechanical proof. Corridor position is published only when Owner provides a
finite numeric position.
"""
from __future__ import annotations

import math
import time

TRANSPORT = "LIVE_READONLY"


class FrameRejected(ValueError):
    pass


def _number(value):
    return type(value) in (int, float) and not isinstance(value, bool) and math.isfinite(value)


def _fresh_field(item, key="value"):
    return isinstance(item, dict) and item.get("state") == "FRESH" and key in item


def _age_ok(age, limit=3.0):
    return _number(age) and 0 <= age < limit


def _bool(value):
    return value if type(value) is bool else None


def _int(value):
    return value if type(value) is int else None


def _sub(ts, **fields):
    body = {"ts_ms": ts}
    body.update({k: v for k, v in fields.items() if v is not None})
    return body


def _vesc_side(item, ts):
    if not isinstance(item, dict) or item.get("state") not in {"FRESH", "STALE"}:
        return None
    if item.get("state") != "FRESH":
        return None
    duty = item.get("duty")
    rpm = item.get("rpm")
    fault = item.get("fault_code")
    body = _sub(
        ts,
        duty=duty if _number(duty) else None,
        rpm=rpm if _number(rpm) else None,
        motor_a=item.get("motor_current_a") if _number(item.get("motor_current_a")) else None,
        battery_a=item.get("battery_current_a") if _number(item.get("battery_current_a")) else None,
        voltage_v=item.get("voltage_v") if _number(item.get("voltage_v")) else None,
        fault=fault if type(fault) is int else None,
        source="vesc.RTData",
        vesc_id=_int(item.get("vesc_id")),
    )
    return body


def _armed(telemetry, diagnostics):
    field = telemetry.get("armed") if isinstance(telemetry, dict) else None
    if _fresh_field(field) and field["value"] in {"ARMED", "DISARMED"}:
        return field["value"] == "ARMED"
    if isinstance(diagnostics, dict) and type(diagnostics.get("pixhawk_disarmed")) is bool:
        age = diagnostics.get("heartbeat_age_s")
        if _age_ok(age, 1.5) or age is None:
            return not diagnostics["pixhawk_disarmed"]
    raise FrameRejected("armed_unconfirmed")


def _heartbeat_ok(telemetry, diagnostics):
    messages = telemetry.get("messages") if isinstance(telemetry, dict) else None
    heartbeat = messages.get("HEARTBEAT") if isinstance(messages, dict) else None
    if isinstance(heartbeat, dict) and heartbeat.get("state") == "FRESH" and _age_ok(heartbeat.get("age_s"), 1.5):
        return True
    if isinstance(telemetry, dict) and telemetry.get("connection") == "CONNECTED":
        return True
    if isinstance(diagnostics, dict) and _age_ok(diagnostics.get("heartbeat_age_s"), 1.5):
        return True
    sys_status = diagnostics.get("sys_status") if isinstance(diagnostics, dict) else None
    return isinstance(sys_status, dict) and _age_ok(sys_status.get("age_s"), 1.5)


def _pwm(diagnostics, telemetry):
    pwm = None
    if isinstance(diagnostics, dict) and isinstance(diagnostics.get("brake_pwm"), dict):
        pwm = diagnostics["brake_pwm"]
    elif isinstance(telemetry, dict) and isinstance(telemetry.get("brake_pwm"), dict):
        pwm = telemetry["brake_pwm"]
    if not isinstance(pwm, dict) or pwm.get("servo_state") != "FRESH":
        return None, None, None
    left, right = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
    command = pwm.get("brake_command")
    brake = command if command in {"APPLY", "RELEASE"} else None
    if brake is None and left == 999 and right == 999:
        brake = "APPLY"
    return (_int(left), _int(right), brake)


def _battery(telemetry, ts):
    if not isinstance(telemetry, dict):
        return None
    voltage = telemetry.get("voltage_v")
    if not _fresh_field(voltage) or not _number(voltage.get("value")) or voltage["value"] <= 0:
        return None
    detail = telemetry.get("voltage_detail") if isinstance(telemetry.get("voltage_detail"), dict) else {}
    source = detail.get("source") if isinstance(detail.get("source"), str) else "BATTERY_OR_SYS_STATUS"
    return _sub(ts, voltage_v=voltage["value"], source=source)


def _ekf3(telemetry):
    ekf = telemetry.get("ekf") if isinstance(telemetry, dict) else None
    report = ekf.get("EKF_STATUS_REPORT") if isinstance(ekf, dict) else None
    if not _fresh_field(report) or not isinstance(report.get("value"), dict):
        return None
    flags = report["value"].get("flags")
    if type(flags) is not int:
        return None
    return (flags & 0x1F) == 0x1F and (flags & 1024) == 0


def _position(nav):
    if not isinstance(nav, dict):
        return None, False, False
    pose_fresh = nav.get("pose_fresh") is True or nav.get("reason") == "VALID_POSE"
    oriented = pose_fresh and nav.get("alignment_verified") is True
    for key in ("corridor_m", "position_m", "x_m"):
        if _number(nav.get(key)):
            return float(nav[key]), True, oriented
    local = nav.get("local_position_ned")
    if isinstance(local, dict) and _number(local.get("x")):
        return float(local["x"]), pose_fresh, oriented
    return None, False, oriented


def map_owner_snapshots(*, telemetry=None, production_stop=None, diagnostics=None,
                        externalnav=None, ts_ms=None, boot_id=None, ack=None):
    if not isinstance(production_stop, dict):
        raise FrameRejected("production_stop_missing")
    stop_latch = _bool(production_stop.get("stop_latch"))
    movement = _bool(production_stop.get("movement_allowed"))
    if stop_latch is None or movement is None:
        raise FrameRejected("stop_or_movement_unconfirmed")
    inhibit = _bool(production_stop.get("inhibit"))
    blocking = production_stop.get("blocking_reasons")
    hold_only = isinstance(blocking, list) and "BRAKE_HOLD_ONLY" in blocking
    if inhibit is None:
        inhibit = bool(hold_only or movement is False)
    telemetry = telemetry if isinstance(telemetry, dict) else {}
    diagnostics = diagnostics if isinstance(diagnostics, dict) else {}
    armed = _armed(telemetry, diagnostics)
    watchdog_ok = _heartbeat_ok(telemetry, diagnostics)
    if not watchdog_ok:
        raise FrameRejected("heartbeat_unconfirmed")
    contacts = production_stop.get("contacts") if isinstance(production_stop.get("contacts"), dict) else {}
    estop = contacts.get("FRONT") == "PRESSED"
    pwm_l, pwm_r, brake = _pwm(diagnostics, telemetry)
    measurement = telemetry.get("speed_mps")
    speed = None
    if isinstance(measurement, dict) and _fresh_field(measurement):
        value = measurement.get("value")
        if _number(value):
            speed = value
    stopped = speed == 0
    position, localized, oriented = _position(externalnav)
    safe = (not stop_latch) and (not inhibit) and movement and (not estop) and watchdog_ok
    ts = int(ts_ms if ts_ms is not None else time.time_ns() // 1_000_000)
    rtdata = telemetry.get("vesc_rtdata") if isinstance(telemetry.get("vesc_rtdata"), dict) else {}
    if not rtdata and isinstance(diagnostics.get("vesc_rtdata"), dict):
        rtdata = diagnostics["vesc_rtdata"]
    vesc_c = _vesc_side(rtdata.get("left"), ts)  # live map: left = VESC ID 2
    vesc_d = _vesc_side(rtdata.get("right"), ts)  # live map: right = VESC ID 1
    battery = _battery(telemetry, ts)
    mode = telemetry.get("flight_mode") if isinstance(telemetry.get("flight_mode"), dict) else {}
    mode_value = mode.get("value") if _fresh_field(mode) and isinstance(mode.get("value"), dict) else {}
    yaw = telemetry.get("yaw_deg") if isinstance(telemetry.get("yaw_deg"), dict) else {}
    service = production_stop.get("web_brake") if isinstance(production_stop.get("web_brake"), dict) else {}
    owner_boot = boot_id or service.get("control_session") or production_stop.get("boot_id")
    data = {
        "pixhawk": _sub(
            ts,
            heartbeat=watchdog_ok,
            mode=mode_value.get("custom_mode") if type(mode_value.get("custom_mode")) is int else None,
            connection=telemetry.get("connection") if isinstance(telemetry.get("connection"), str) else None,
            ekf3=_ekf3(telemetry),
        ),
        "safety": _sub(
            ts,
            stop=stop_latch,
            inhibit=inhibit,
            movement_allowed=movement,
            hold_only=hold_only,
            gpio17=contacts.get("FRONT") != "PRESSED" if contacts else None,
        ),
        "owner": _sub(ts, boot_id=owner_boot if isinstance(owner_boot, str) else None, heartbeat=True,
                      readonly=True, serial_owner="physical"),
        "traction": _sub(ts, allowed=False, movement_allowed=movement),
        "brakes": _sub(ts, command=brake, pwm_l_us=pwm_l, pwm_r_us=pwm_r, pwm_is_proof=False,
                       hold_only=hold_only, mechanical_state="UNKNOWN"),
        "elrs": _sub(ts, traction_allowed=False, failsafe=None),
    }
    if battery:
        data["battery"] = battery
    voltage_diag = telemetry.get("voltage_diagnostics")
    power_diag = {}
    if isinstance(voltage_diag, dict):
        for name in ("BATTERY_STATUS", "SYS_STATUS"):
            item = voltage_diag.get(name)
            if isinstance(item, dict):
                reason, age = item.get("reason"), item.get("age_s")
                power_diag[name] = dict(
                    received=item.get("received") if type(item.get("received")) is bool else None,
                    reason=reason if isinstance(reason, str) else None,
                    age_ms=round(age * 1000) if _number(age) and age >= 0 else None)
    if rtdata:
        power_diag["vesc_rtdata"] = {
            key: rtdata[key] for key in ("frame_count", "rtdata_count")
            if type(rtdata.get(key)) is int and rtdata[key] >= 0}
        required = rtdata.get("can_forward_required")
        if type(required) is bool:
            power_diag["vesc_rtdata"]["can_forward_required"] = required
    if power_diag:
        data["power_diagnostics"] = _sub(ts, **power_diag)
    esc = telemetry.get("esc_diagnostics")
    groups = esc.get("groups") if isinstance(esc, dict) else None
    if isinstance(groups, list):
        channels = []
        for group in groups:
            if not isinstance(group, dict) or group.get("matches_current_autopilot") is not True:
                continue
            source = group.get("message_type")
            age = group.get("age_s")
            controllers = group.get("controllers")
            if (not isinstance(source, str) or not source.startswith("ESC_TELEMETRY_")
                    or not _number(age) or age < 0 or not isinstance(controllers, list)):
                continue
            fresh = group.get("state") == "FRESH"
            for item in controllers:
                if not isinstance(item, dict):
                    continue
                esc_id, voltage = item.get("esc_number"), item.get("voltage_v")
                if type(esc_id) is int and esc_id > 0 and _number(voltage) and voltage > 0:
                    channel = dict(id=esc_id, source=source, unit="V",
                                   voltage_v=voltage if fresh else None,
                                   age_ms=round(age * 1000), fresh=fresh)
                    for field in ("current_a", "rpm", "temperature_c"):
                        sample = item.get(field)
                        if field in item:
                            channel[field] = sample if fresh and _number(sample) and sample > 0 else None
                    channels.append(channel)
        if channels:
            data["esc"] = _sub(ts, channels=channels)
    if vesc_c:
        data["vesc_c"] = vesc_c
    if vesc_d:
        data["vesc_d"] = vesc_d
    if isinstance(externalnav, dict):
        data["externalnav"] = _sub(
            ts,
            pose_fresh=externalnav.get("pose_fresh") is True,
            tx_enabled=externalnav.get("tx_enabled") if type(externalnav.get("tx_enabled")) is bool else None,
            marker=_int(externalnav.get("marker")),
            reason=externalnav.get("reason") if isinstance(externalnav.get("reason"), str) else None,
            observe_only=externalnav.get("tx_enabled") is False or externalnav.get("nav_bench_tx") is False,
            yaw_deg=yaw.get("value") if _fresh_field(yaw) and _number(yaw.get("value")) else None,
        )
    rc = diagnostics.get("rc") if isinstance(diagnostics.get("rc"), dict) else {}
    channels = rc.get("channels") if isinstance(rc.get("channels"), dict) else None
    if channels:
        ordered = []
        for index in range(1, 9):
            value = channels.get(str(index), channels.get(index))
            ordered.append(value if type(value) is int else None)
        data["elrs"]["channels"] = ordered
        if _int(rc.get("rssi")) is not None:
            data["elrs"]["rssi"] = rc["rssi"]
    frame = dict(
        transport=TRANSPORT,
        ts_ms=ts,
        armed=armed,
        stopped=True if stopped else False,
        safe=safe,
        localized=localized,
        oriented=oriented,
        position_m=position,
        speed_mps=speed,
        inhibit=inhibit,
        watchdog_ok=watchdog_ok,
        estop=estop,
        brake=brake,
        pwm_l_us=pwm_l,
        pwm_r_us=pwm_r,
        data=data,
        readonly=True,
    )
    if ack:
        frame["ack"] = ack
    return frame
