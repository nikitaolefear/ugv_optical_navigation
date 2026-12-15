#!/usr/bin/env python3
"""Short HOLD-only acceptance after integrated hold_runner install."""
from __future__ import annotations

import hashlib
import json
import subprocess
import time
import urllib.request
from pathlib import Path

LIVE = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py")
EXPECTED = "fd2a6215b8c037c160b0df024882b18e957b29459a1f97a33826488912b9bc15"
UNIT = "ugv-hmi.service"
BOOT = "70186241-b128-4f9c-8ef1-1a6e9358c987"
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")


def http(path, *, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def main():
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    digest = hashlib.sha256(LIVE.read_bytes()).hexdigest()
    text = LIVE.read_text(encoding="utf-8", errors="replace")
    dropin = DROPIN.read_text(encoding="utf-8")
    pid = subprocess.check_output(
        ["systemctl", "show", UNIT, "-p", "MainPID", "--value"], text=True
    ).strip()
    holders = subprocess.check_output(
        ["fuser", "/dev/ttyACM1"], stderr=subprocess.DEVNULL, text=True
    ).split()
    tel = http("/api/service/telemetry")
    stop = http("/api/production-stop")
    status = http("/api/service/status")
    mode = http("/api/telemetry", port=8082)["flight_mode"]
    brake = tel["brake_pwm"]
    ok = (
        boot == BOOT
        and digest == EXPECTED
        and "web_manual_visodom_tx" in text
        and "SEPARATE_WEB_MANUAL_ADMISSION_REQUIRED" in text
        and "current-hold-only" in text
        and "VESC_ISOLATED_WEB_MANUAL" not in dropin
        and "current-hold-only" in dropin
        and pid != "0"
        and holders == [pid]
        and status.get("service_mode") is False
        and status.get("motor_test_active") is False
        and tel["armed"]["state"] == "FRESH"
        and tel["armed"]["value"] == "DISARMED"
        and mode["state"] == "FRESH"
        and mode["value"]["custom_mode"] == 4
        and brake["servo_state"] == "FRESH"
        and (brake["servo5_raw_us"], brake["servo6_raw_us"]) == (999, 999)
        and stop.get("stop_latch") is True
        and stop.get("movement_allowed") is False
        and INHIBIT.is_file()
    )
    result = {
        "ok": ok,
        "boot": boot,
        "live_sha256": digest,
        "owner": pid,
        "holders": holders,
        "service_mode": status.get("service_mode"),
        "armed": tel["armed"],
        "mode": mode,
        "pwm": [brake.get("servo5_raw_us"), brake.get("servo6_raw_us")],
        "stop": stop.get("stop_latch"),
        "movement": stop.get("movement_allowed"),
        "inhibit": INHIBIT.is_file(),
        "dropin_hold_only": "current-hold-only" in dropin and "VESC_ISOLATED_WEB_MANUAL" not in dropin,
        "guards": {
            "service_enter": "SEPARATE_WEB_MANUAL_ADMISSION_REQUIRED" in text,
            "web_manual_tx": "web_manual_visodom_tx" in text,
            "auto_hold": "current-hold-only" in text,
        },
    }
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if ok else 2)


if __name__ == "__main__":
    raise SystemExit(main())
