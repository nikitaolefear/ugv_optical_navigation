#!/usr/bin/env python3
"""Probe live Owner state for DAY44 dual-control decision (no motion)."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

OUT = Path("/home/ugvs2/.local/state/ugv-hmi/day44-fc-mt-simultaneous-probe.json")


def get(url: str, timeout: float = 2.0):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return None, {"error": type(exc).__name__, "detail": str(exc), "url": url}


def main() -> None:
    ports = {}
    for port, path in (
        (8084, "/api/bench/stop-reset-status"),
        (8084, "/api/service/status"),
        (8082, "/api/telemetry"),
        (8084, "/api/owner-diagnostics"),
        (8082, "/api/production"),
        (5000, "/api/telemetry"),
    ):
        status, body = get(f"http://127.0.0.1:{port}{path}")
        ports[f"{port}{path}"] = {"http": status, "body": body}

    sm_path = Path(
        "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/service_mode.py"
    )
    sm_text = sm_path.read_text(encoding="utf-8", errors="replace")
    unit = Path(
        "/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf"
    ).read_text(encoding="utf-8", errors="replace")

    out = {
        "apis": ports,
        "service_mode_has_dual_patch": "DUAL_MT_OTHER_MOTOR" in sm_text,
        "service_mode_blocks_second_mt": "MOTOR_TEST_ALREADY_ACTIVE" in sm_text,
        "owner_exec_has_first_motion_traction": "--first-motion-traction" in unit,
        "owner_isolated_web_manual": "VESC_ISOLATED_WEB_MANUAL" in unit,
        "decision_ref": {
            "rover_tag": "Rover-4.7.2",
            "motor_test_single_instance": True,
            "second_do_motor_test_replaces_first": True,
            "install_dual_mt_owner_patch": False,
            "simultaneous_path": "UGVTRACTN1 / set_steering_and_throttle(0, duty) skid mixer, DUTY_LIMIT=0.02",
        },
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out["decision_ref"], ensure_ascii=False))
    print("service_mode_has_dual_patch", out["service_mode_has_dual_patch"])
    print("first_motion_traction", out["owner_exec_has_first_motion_traction"])
    print("out", str(OUT))


if __name__ == "__main__":
    main()
