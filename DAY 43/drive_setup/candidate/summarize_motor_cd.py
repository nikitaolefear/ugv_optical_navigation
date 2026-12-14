#!/usr/bin/env python3
import json

d = json.load(open("/tmp/day43-motor-cd-result.json", encoding="utf-8"))
for key in ("motor_C", "motor_D"):
    m = d[key]
    print("====", key)
    print("mapping", m["mapping"])
    print("status", m["status_last"])
    print("peak", m["peak"])
    print("faults", m["fault_codes_seen"])
    print(
        "stopped",
        m["stopped"],
        "stop_delay",
        m.get("stop_delay_after_cmd_s"),
        "elapsed",
        round(m["elapsed_s"], 3),
    )
    print(
        "before_rpm",
        m["before"]["left"]["rpm"],
        m["before"]["right"]["rpm"],
        "duty",
        m["before"]["left"]["duty"],
        m["before"]["right"]["duty"],
        "V",
        m["before"]["left"]["voltage_v"],
        m["before"]["right"]["voltage_v"],
    )
    print("after_rpm", m["after"]["left"]["rpm"], m["after"]["right"]["rpm"])
    print("brake_during", m.get("brake_pwm_during"))
    best = max(
        m["samples"],
        key=lambda s: abs(float(s["left"].get("duty") or 0))
        + abs(float(s["right"].get("duty") or 0)),
    )
    print(
        "peak_sample_t",
        round(best["t"], 3),
        "L",
        {
            k: best["left"].get(k)
            for k in (
                "rpm",
                "duty",
                "voltage_v",
                "motor_current_a",
                "battery_current_a",
                "fault_code",
                "vesc_id",
            )
        },
        "R",
        {
            k: best["right"].get(k)
            for k in (
                "rpm",
                "duty",
                "voltage_v",
                "motor_current_a",
                "battery_current_a",
                "fault_code",
                "vesc_id",
            )
        },
    )
print("precheck", d.get("precheck"))
print("final_pwm", d["final"]["pwm"])
print("final_armed", d["final"]["armed"])
print("final_sole", d["final"]["sole"])
print("final_stop_latch", d["final"]["stop_latch"])
print("final_brake_release", d["final"]["brake_release"])
print("ok", d.get("ok"))
