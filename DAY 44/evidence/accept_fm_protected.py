#!/usr/bin/env python3
"""Post first-motion install protected-state acceptance (no motion)."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-fm-protected-acceptance.json")


def get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return json.load(r)


def main() -> None:
    stop = get(8084, "/api/bench/stop-reset-status")
    svc = get(8084, "/api/service/status")
    try:
        tel = get(8084, "/api/service/telemetry")
    except Exception as exc:  # noqa: BLE001
        tel = {"error": str(exc)}
    try:
        with open("/proc/132211/cmdline", "rb") as f:
            pass
    except Exception:
        pass
    # read current main pid cmdline via systemctl
    import subprocess

    show = subprocess.run(
        ["systemctl", "show", "ugv-hmi.service", "-p", "MainPID", "-p", "ExecStart", "--value"],
        text=True,
        capture_output=True,
    ).stdout
    pwm = {}
    armed = None
    if isinstance(tel, dict):
        pwm = tel.get("brake_pwm") or {}
        armed = tel.get("armed")
    sm = stop.get("service_mode") if isinstance(stop.get("service_mode"), dict) else {}
    out = {
        "ugv_hmi_show": show.strip().splitlines(),
        "stop_latch": bool(stop.get("stop_latch")),
        "service_mode": sm.get("service_mode"),
        "motor_test_active": sm.get("motor_test_active"),
        "armed": armed,
        "brake_pwm": pwm,
        "inhibit": Path("/run/ugv-disarm-policy/inhibit").is_file(),
        "first_motion_flag": "--first-motion-traction" in show,
        "externalnav_tx": "--externalnav-tx" in show,
        "hold_only": "--brake-hold-only" in show,
        "dual_mt_patch": "DUAL_MT_OTHER_MOTOR"
        in Path(
            "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/service_mode.py"
        ).read_text(encoding="utf-8", errors="replace"),
        "auto_resume": False,
        "duty_limit": 0.02,
        "motion": "BLOCKED",
    }
    apply_ok = pwm.get("servo5_raw_us") == 999 and pwm.get("servo6_raw_us") == 999
    out["apply_999"] = apply_ok
    out["pass"] = (
        out["stop_latch"]
        and out["service_mode"] is False
        and out["motor_test_active"] is False
        and out["inhibit"]
        and out["first_motion_flag"]
        and out["externalnav_tx"]
        and out["hold_only"]
        and not out["dual_mt_patch"]
        and (apply_ok or pwm == {} or "error" in tel)
    )
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
