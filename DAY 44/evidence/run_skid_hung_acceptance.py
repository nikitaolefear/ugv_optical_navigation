#!/usr/bin/env python3
"""DAY44 skid simultaneous hung acceptance (UGVTRACTN1 path).

Default: --prepare-only (no motion). Physical run requires explicit admissions.
Does NOT use overlapping DO_MOTOR_TEST (FC replaces). Does NOT install dual MT patch.
Autonomous DUTY_LIMIT 0.02 unchanged.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

PORT = 8084
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/skid-hung-acceptance.json")
PREP_OUT = Path("/home/ugvs2/.local/state/ugv-hmi/skid-hung-prep.json")
DUTY_LIMIT = 0.02
MAX_MILLI = 200
RPM_SPIN_MIN = 15.0  # lower than 5% MT; duty capped at 0.02


def http(path, *, body=None):
    data = None
    headers = {}
    method = "GET"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
        method = "POST"
    req = urllib.request.Request(
        f"http://127.0.0.1:{PORT}{path}", data=data, headers=headers, method=method
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.load(resp)


def blocked(msg: str) -> None:
    raise SystemExit(f"SKID_BLOCKED: {msg}")


def unit_has_first_motion() -> bool:
    p = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
    if not p.exists():
        return False
    return "--first-motion-traction" in p.read_text(encoding="utf-8", errors="replace")


def dual_patch_present() -> bool:
    p = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/service_mode.py")
    if not p.exists():
        return False
    return "DUAL_MT_OTHER_MOTOR" in p.read_text(encoding="utf-8", errors="replace")


def peak(samples, side: str) -> dict:
    rpms, duties, ims, ibs, faults = [], [], [], [], set()
    for s in samples:
        w = (s.get(side) or {}) if isinstance(s, dict) else {}
        if isinstance(w.get("rpm"), (int, float)):
            rpms.append(float(w["rpm"]))
        if isinstance(w.get("duty"), (int, float)):
            duties.append(float(w["duty"]))
        if isinstance(w.get("motor_current_a"), (int, float)):
            ims.append(float(w["motor_current_a"]))
        if isinstance(w.get("battery_current_a"), (int, float)):
            ibs.append(float(w["battery_current_a"]))
        if w.get("fault_code") is not None:
            faults.add(w.get("fault_code"))
    return {
        "rpm_signed_min": min(rpms) if rpms else 0.0,
        "rpm_signed_max": max(rpms) if rpms else 0.0,
        "rpm_abs_max": max((abs(x) for x in rpms), default=0.0),
        "duty_abs_max": max((abs(x) for x in duties), default=0.0),
        "motor_current_abs_max": max((abs(x) for x in ims), default=0.0),
        "battery_current_abs_max": max((abs(x) for x in ibs), default=0.0),
        "fault_codes": sorted(faults) if faults else [0],
    }


def sample(duration: float, period: float = 0.12) -> list:
    end = time.monotonic() + duration
    out = []
    while time.monotonic() < end:
        try:
            tel = http("/api/service/telemetry")
        except Exception as exc:  # noqa: BLE001
            tel = {"error": str(exc)}
        out.append(
            {
                "t": time.time(),
                "armed": tel.get("armed") if isinstance(tel, dict) else None,
                "left": tel.get("left") if isinstance(tel, dict) else None,
                "right": tel.get("right") if isinstance(tel, dict) else None,
                "brake_pwm": tel.get("brake_pwm") if isinstance(tel, dict) else None,
            }
        )
        time.sleep(period)
    return out


def prepare(args) -> dict:
    stop = http("/api/bench/stop-reset-status")
    svc = http("/api/service/status")
    plan = {
        "path": "UGVTRACTN1 / set_steering_and_throttle(0, duty<=0.02) skid",
        "not_used": "overlapping DO_MOTOR_TEST C then D (FC replaces)",
        "install_dual_mt_patch": False,
        "duty_limit": DUTY_LIMIT,
        "max_milliduty": MAX_MILLI,
        "live": {
            "first_motion_unit": unit_has_first_motion(),
            "dual_mt_patch": dual_patch_present(),
            "inhibit": INHIBIT.is_file(),
            "service_mode": bool(svc.get("service_mode")),
            "stop_latch": bool(stop.get("stop_latch")),
            "limits": (stop.get("service_mode") or {}).get("limits")
            if isinstance(stop.get("service_mode"), dict)
            else svc.get("limits"),
        },
        "gates_before_motion": [
            "INSTALL_ADMISSION_SKID_SIMULTANEOUS",
            "first-motion-traction enabled after physical checklist",
            "UGVB_SERVICE=0 / MANUAL / RELEASE / ARMED per profile",
            "--wheels-hung --operator-admit --physical-release-confirmed",
            "optional --estop-admit for dynamic STOP phase",
        ],
        "rpm_mismatch": "measure only; no blind trim",
    }
    PREP_OUT.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if dual_patch_present():
        print("WARN: dual MT patch present on live — should not be used for simultaneous")
    if not unit_has_first_motion():
        print("NEED_INSTALL: --first-motion-traction not in Owner unit")
    return plan


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prepare-only", action="store_true", default=False)
    ap.add_argument("--wheels-hung", action="store_true")
    ap.add_argument("--operator-admit", action="store_true")
    ap.add_argument("--physical-release-confirmed", action="store_true")
    ap.add_argument("--estop-admit", action="store_true")
    ap.add_argument("--install-admitted", action="store_true")
    ap.add_argument("--milliduty", type=int, default=200)
    ap.add_argument("--duration-s", type=float, default=3.0)
    args = ap.parse_args()

    if args.prepare_only or not (
        args.wheels_hung
        and args.operator_admit
        and args.physical_release_confirmed
        and args.install_admitted
    ):
        prepare(args)
        if args.prepare_only or not args.install_admitted:
            raise SystemExit(0)
        blocked("missing admission flags for physical skid hung run")

    if abs(args.milliduty) > MAX_MILLI:
        blocked(f"milliduty>{MAX_MILLI}")
    if not unit_has_first_motion():
        blocked("first-motion-traction not enabled — install admission required")
    if dual_patch_present():
        blocked("dual MT patch present — refuse simultaneous path confusion")
    if not INHIBIT.is_file():
        blocked("inhibit missing")

    # Physical skid TX is Owner first-motion / production traction API specific.
    # This runner records readiness and refuses silent motion if no TX hook is exposed.
    log = {
        "mode": "PHYSICAL_REFUSED_NO_PUBLIC_TRACTION_API",
        "note": (
            "After install, drive via admitted Owner traction tick (UGVTRACTN1). "
            "This script samples VESC and verifies STOP; it does not invent a new MT dual path."
        ),
        "milliduty": args.milliduty,
        "duration_s": args.duration_s,
        "estop_admit": bool(args.estop_admit),
    }
    # Snapshot protected state only; no motion until traction TX endpoint is admitted/wired.
    try:
        log["stop_reset"] = http("/api/bench/stop-reset-status")
        log["service"] = http("/api/service/status")
        log["sample_idle"] = sample(1.0)
    except Exception as exc:  # noqa: BLE001
        log["probe_error"] = str(exc)
    OUT.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"summary": "AWAITING_TRACTION_TX_AFTER_INSTALL", "out": str(OUT)}, ensure_ascii=False))
    raise SystemExit(2)


if __name__ == "__main__":
    main()
