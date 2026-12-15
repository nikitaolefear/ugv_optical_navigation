#!/usr/bin/env python3
"""Probe FIRST MOTION physical-acceptance gates (no motion)."""
from __future__ import annotations

import json
import subprocess
import urllib.request
from pathlib import Path

OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-fm-physical-gates.json")


def http(port: int, path: str):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
            return json.load(r)
    except Exception as exc:  # noqa: BLE001
        return {"error": type(exc).__name__, "detail": str(exc)}


def main() -> None:
    stop = http(8084, "/api/bench/stop-reset-status")
    svc = http(8084, "/api/service/status")
    tel = http(8084, "/api/service/telemetry")
    show = subprocess.run(
        ["systemctl", "show", "ugv-hmi.service", "-p", "ExecStart", "--value"],
        text=True,
        capture_output=True,
    ).stdout
    sm = stop.get("service_mode") if isinstance(stop.get("service_mode"), dict) else {}
    pwm = tel.get("brake_pwm") if isinstance(tel, dict) else {}
    left = tel.get("left") if isinstance(tel, dict) else {}
    right = tel.get("right") if isinstance(tel, dict) else {}
    gates = {
        "first_motion_flag": "--first-motion-traction" in show,
        "hold_only": "--brake-hold-only" in show,
        "web_manual_isolated": "VESC_ISOLATED_WEB_MANUAL" in show,
        "externalnav_tx": "--externalnav-tx" in show,
        "inhibit": Path("/run/ugv-disarm-policy/inhibit").is_file(),
        "stop_latch": bool(stop.get("stop_latch")),
        "service_off": sm.get("service_mode") is False,
        "mt_inactive": sm.get("motor_test_active") is False,
        "apply_999": isinstance(pwm, dict)
        and pwm.get("servo5_raw_us") == 999
        and pwm.get("servo6_raw_us") == 999,
        "armed": tel.get("armed") if isinstance(tel, dict) else None,
        "package_ok": Path("/var/lib/ugv-day42-first-motion/owner_wiring.py").is_file(),
        "traction_lock": Path("/var/lib/ugv-day42-first-motion/TRACTION.lock").is_file(),
        "dual_mt_patch": "DUAL_MT_OTHER_MOTOR"
        in Path(
            "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/service_mode.py"
        ).read_text(encoding="utf-8", errors="replace"),
    }
    blockers_for_ugvtractn1 = []
    if gates["hold_only"]:
        blockers_for_ugvtractn1.append("HOLD_ONLY_MILLIDUTY_ZERO")
    if gates["stop_latch"]:
        blockers_for_ugvtractn1.append("STOP_LATCH")
    if gates["web_manual_isolated"]:
        blockers_for_ugvtractn1.append("WEB_MANUAL_SERVICE3_BLOCKS_LUA_TRACTION")
    if gates["inhibit"]:
        blockers_for_ugvtractn1.append("INHIBIT_PRESENT")
    if not gates["first_motion_flag"]:
        blockers_for_ugvtractn1.append("FIRST_MOTION_FLAG_OFF")
    out = {
        "gates": gates,
        "idle_vesc": {"left": left, "right": right},
        "brake_pwm": pwm,
        "duty_limit": 0.02,
        "auto_resume": False,
        "ugvtractn1_nonzero_ready": len(blockers_for_ugvtractn1) == 0,
        "blockers_for_ugvtractn1_nonzero": blockers_for_ugvtractn1,
        "next_operator_steps": [
            "MOTOR_RECONNECT_ADMISSION after power isolation",
            "confirm FM readiness",
            "SERVICE RELEASE + physical brake free confirm (wheels hung)",
            "separate MOTION_WINDOW admission to leave HOLD-only/WEB MANUAL for UGVTRACTN1",
            "hung skid + normal stop + E-STOP",
            "outing admission",
        ],
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
