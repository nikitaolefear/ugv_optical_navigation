#!/usr/bin/env python3
"""Confirm FIRST MOTION readiness after motor reconnect admission (no motion)."""
from __future__ import annotations

import argparse
import json
import subprocess
import urllib.request
from pathlib import Path

OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-fm-ready-after-reconnect.json")


def http(path: str):
    with urllib.request.urlopen(f"http://127.0.0.1:8084{path}", timeout=5) as r:
        return json.load(r)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--motor-reconnect-admitted", action="store_true")
    args = ap.parse_args()
    stop = http("/api/bench/stop-reset-status")
    tel = http("/api/service/telemetry")
    show = subprocess.run(
        ["systemctl", "show", "ugv-hmi.service", "-p", "ExecStart", "--value"],
        text=True,
        capture_output=True,
    ).stdout
    sm = stop.get("service_mode") if isinstance(stop.get("service_mode"), dict) else {}
    left = tel.get("left") or {}
    right = tel.get("right") or {}
    pwm = tel.get("brake_pwm") or {}
    ready = {
        "motor_reconnect_admitted": bool(args.motor_reconnect_admitted),
        "first_motion": "--first-motion-traction" in show,
        "package": Path("/var/lib/ugv-day42-first-motion/owner_wiring.py").is_file(),
        "no_traction_lock": not Path("/var/lib/ugv-day42-first-motion/TRACTION.lock").is_file(),
        "inhibit": Path("/run/ugv-disarm-policy/inhibit").is_file(),
        "stop_latch": bool(stop.get("stop_latch")),
        "service_off": sm.get("service_mode") is False,
        "mt_off": sm.get("motor_test_active") is False,
        "disarmed": (tel.get("armed") or {}).get("value") == "DISARMED",
        "apply_999": pwm.get("servo5_raw_us") == 999 and pwm.get("servo6_raw_us") == 999,
        "vesc_idle": abs(float(left.get("rpm") or 0)) < 1
        and abs(float(right.get("rpm") or 0)) < 1
        and left.get("fault_code") == 0
        and right.get("fault_code") == 0,
        "vesc_voltage_l": left.get("voltage_v"),
        "vesc_voltage_r": right.get("voltage_v"),
        "duty_limit": 0.02,
        "auto_resume": False,
    }
    ready["pass"] = all(
        [
            ready["motor_reconnect_admitted"],
            ready["first_motion"],
            ready["package"],
            ready["no_traction_lock"],
            ready["inhibit"],
            ready["stop_latch"],
            ready["service_off"],
            ready["mt_off"],
            ready["disarmed"],
            ready["apply_999"],
            ready["vesc_idle"],
        ]
    )
    OUT.write_text(json.dumps(ready, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(ready, indent=2, ensure_ascii=False))
    raise SystemExit(0 if ready["pass"] else 2)


if __name__ == "__main__":
    main()
