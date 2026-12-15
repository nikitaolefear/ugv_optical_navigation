#!/usr/bin/env python3
"""Confirm VisOdom healthy, RC link, SERVICE/MT readiness. No ARM/MT/RELEASE."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")


def http(path, *, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


def main():
    dropin = DROPIN.read_text(encoding="utf-8")
    nav = http("/api/externalnav")
    align = http("/api/alignment-status")
    status = http("/api/service/status")
    stop = http("/api/production-stop")
    mt = http("/api/bench/motor-test/status")
    tel8084 = http("/api/service/telemetry")
    tel8082 = http("/api/telemetry", port=8082)

    # Sample nav TX for a short window.
    sent0 = int(nav.get("sent") or 0)
    time.sleep(1.0)
    nav2 = http("/api/externalnav")
    sent1 = int(nav2.get("sent") or 0)

    flight = tel8082.get("flight_mode") or {}
    armed = tel8084.get("armed") or tel8082.get("armed")
    try:
        diag = http("/api/owner-diagnostics")
    except Exception:  # noqa: BLE001
        diag = {}
    rc_block = diag.get("rc") if isinstance(diag, dict) else {}

    visodom_healthy = bool(
        nav2.get("tx_enabled") is True
        and nav2.get("alignment_verified") is True
        and nav2.get("pose_fresh") is True
        and nav2.get("reason") == "VALID_POSE"
        and nav2.get("marker") in (23, 24, 25)
        and sent1 > sent0
    )
    limits = status.get("limits") or {}
    service_mt_ready = bool(
        status.get("service_mode") is False  # inactive until enter
        and float(limits.get("throttle_pct_max", 0)) >= 15.0
        and float(limits.get("duration_s_max", 0)) >= 5.0
        and float(limits.get("duty_abort", 1)) <= 0.02
        and "VESC_ISOLATED_WEB_MANUAL" in dropin
        and "--externalnav-tx" in dropin
        and INHIBIT.is_file()
        and stop.get("stop_latch") is True
        and stop.get("movement_allowed") is False
        and mt.get("pending") is None
    )

    rc_healthy = None
    rc_detail = {"rc_block": rc_block}
    if isinstance(rc_block, dict) and rc_block:
        age = rc_block.get("age_s")
        rc_healthy = isinstance(age, (int, float)) and 0 <= age < 2.0
        rc_detail["age_s"] = age
        rc_detail["rssi"] = rc_block.get("rssi")
        ch = rc_block.get("channels") or {}
        rc_detail["ch3"] = ch.get("3") or ch.get(3)

    result = {
        "visodom_healthy": visodom_healthy,
        "rc_healthy": rc_healthy,
        "service_mt_profile_ready": service_mt_ready,
        "dropin_has_web_manual": "VESC_ISOLATED_WEB_MANUAL" in dropin,
        "dropin_has_tx": "--externalnav-tx" in dropin,
        "nav": {
            "tx_enabled": nav2.get("tx_enabled"),
            "sent_before": sent0,
            "sent_after": sent1,
            "sent_delta": sent1 - sent0,
            "alignment_verified": nav2.get("alignment_verified"),
            "marker": nav2.get("marker"),
            "reason": nav2.get("reason"),
            "pose_fresh": nav2.get("pose_fresh"),
            "tx_fresh": nav2.get("tx_fresh"),
        },
        "alignment": align,
        "service": {
            "service_mode": status.get("service_mode"),
            "limits": limits,
            "bench_enabled": status.get("bench_enabled"),
        },
        "stop": {
            "stop_latch": stop.get("stop_latch"),
            "movement_allowed": stop.get("movement_allowed"),
            "inhibit": INHIBIT.is_file(),
        },
        "armed": armed,
        "flight_mode": flight,
        "rc_detail": rc_detail,
        "motor_test_pending": mt.get("pending"),
    }
    print(json.dumps(result, indent=2, default=str))
    out = Path("/var/lib/ugv-day44-extnav-svc/visodom-rc-service-mt.json")
    try:
        out.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    except OSError:
        Path("/tmp/visodom-rc-service-mt.json").write_text(
            json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8"
        )
    return 0 if visodom_healthy and service_mt_ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
