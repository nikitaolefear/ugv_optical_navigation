"""Synthetic DEMO telemetry frames for the Beta1 Owner protocol."""
from __future__ import annotations

from .plant import Plant, now_ms


def _sub(ts: int, **fields):
    body = {"ts_ms": ts, "demo": True, "source": "DEMO"}
    body.update(fields)
    return body


def build_frame(plant: Plant, *, ts_ms: int | None = None, ack: dict | None = None) -> dict:
    ts = int(ts_ms if ts_ms is not None else now_ms())
    flags = plant.frame_flags()
    speed = flags["speed_mps"]
    pos = flags["position_m"]
    duty = 0.0 if plant.stopped() else max(-0.15, min(0.15, speed / 1.0 * 0.12))
    rpm = 0.0 if plant.stopped() else speed * 420.0
    current = 0.4 if plant.stopped() else 1.2 + abs(speed) * 4.0
    fault = 3 if plant.faults["vesc_fault"] else 0
    markers = []
    if pos is not None:
        for row in plant.profile["markers"]:
            if abs(row["m"] - pos) <= 1.3:
                markers.append(int(row["id"]))
    data = {
        "battery": _sub(ts, voltage_v=round(48.2 - (100 - plant.battery_soc) * 0.02, 2),
                        current_a=round(current, 3), power_w=round(48.0 * current, 2),
                        soc_pct=round(plant.battery_soc, 2), temp_c=29.4),
        "vesc_c": _sub(ts, duty=round(duty, 4), rpm=round(rpm, 1), motor_a=round(current * 0.5, 3),
                       battery_a=round(current * 0.5, 3), temp_c=34.1, fault=fault, voltage_v=48.1),
        "vesc_d": _sub(ts, duty=round(duty, 4), rpm=round(rpm, 1), motor_a=round(current * 0.5, 3),
                       battery_a=round(current * 0.5, 3), temp_c=33.8, fault=fault, voltage_v=48.1),
        "externalnav": _sub(ts, hz=20.0, yaw_deg=0.0, markers=len(markers),
                            localized=flags["localized"], position_m=pos),
        "camera": _sub(ts, hz=15.0, markers=markers, aruco=True),
        "pi": _sub(ts, temp_c=51.2, heartbeat=True, cpu_pct=18.0),
        "pixhawk": _sub(ts, heartbeat=True, mode=plant.pixhawk_mode(), ekf3=True,
                        command_ack=True, statustext="DEMO"),
        "can": _sub(ts, rx=120, tx=118, hz=50.0),
        "mavlink": _sub(ts, rx=80, tx=40, hz=10.0, command_ack=True),
        "elrs": _sub(ts, traction_allowed=plant.rc_traction_allowed, channels=[1500] * 8, failsafe=False, rx=200, tx=0),
        "wifi": _sub(ts, rssi=-48, rssi_dbm=-48, heartbeat=True),
        "owner": _sub(ts, link_epoch=plant.link_epoch, boot_id=plant.boot_id, heartbeat=True, watchdog_ok=plant.watchdog_ok),
        "safety": _sub(ts, failsafe=plant.estop, gpio17=not plant.estop,
                       inhibit=plant.inhibit, stop=plant.stop_latched),
        "traction": _sub(ts, duty=round(duty, 4), allowed=not plant._traction_blocked()),
        "brakes": _sub(ts, engineering=plant.engineering, revision=plant.revision, command=plant.brake, pwm_l_us=flags["pwm_l_us"],
                       pwm_r_us=flags["pwm_r_us"], pwm_is_proof=False),
    }
    frame = dict(flags)
    frame["ts_ms"] = ts
    frame["data"] = data
    frame["demo"] = True
    frame["label"] = "DEMO"
    if ack:
        frame["ack"] = ack
    return frame
