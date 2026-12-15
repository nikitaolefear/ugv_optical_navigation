#!/usr/bin/env python3
"""Fix path: confirm VisOdom healthy with ExternalNav TX inside SERVICE MODE.

No PWM bypass. No ARMING_CHECK weaken. Does not run full physical C/D ramp.
Optional --probe-mt sends one C 5%/1s to capture ACK/ARM/SERVO after VisOdom healthy.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

PORT = 8084
OUT = Path("/home/ugvs2/.local/state/ugv-hmi/visodom-service-tx.json")
JOURNAL = Path("/home/ugvs2/.local/state/ugv-hmi/motor-test-journal.jsonl")


def http(path, *, method="GET", body=None, port=PORT):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
        method = "POST"
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method=method
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.load(resp)


def prearm_bits(diag):
    ss = diag.get("sys_status") or {}
    health = int(ss.get("health") or 0)
    present = int(ss.get("present") or 0)
    return {
        "prearm_check_healthy": bool(health & (1 << 28)),
        "vision_position_healthy": bool(health & (1 << 7)),
        "vision_position_present": bool(present & (1 << 7)),
        "visodom_texts": [
            t
            for t in (diag.get("statustext") or [])
            if "VisOdom" in str(t.get("text") or "")
            or "PreArm" in str(t.get("text") or "")
        ][-10:],
        "sys_status": ss,
    }


def nav_sample(seconds=2.0):
    a = http("/api/externalnav")
    time.sleep(seconds)
    b = http("/api/externalnav")
    return {
        "tx_enabled": b.get("tx_enabled"),
        "pose_fresh": b.get("pose_fresh"),
        "alignment_verified": b.get("alignment_verified"),
        "marker": b.get("marker"),
        "reason": b.get("reason"),
        "sent_a": int(a.get("sent") or 0),
        "sent_b": int(b.get("sent") or 0),
        "sent_delta": int(b.get("sent") or 0) - int(a.get("sent") or 0),
        "tx_fresh": b.get("tx_fresh"),
    }


def journal_tail(n=80):
    if not JOURNAL.exists():
        return []
    lines = JOURNAL.read_text(encoding="utf-8", errors="ignore").splitlines()
    rows = []
    for line in lines[-n:]:
        try:
            rows.append(json.loads(line))
        except Exception:
            continue
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe-mt", action="store_true")
    parser.add_argument("--i-have-live-admission", action="store_true", required=True)
    args = parser.parse_args()

    result = {
        "before_service": {
            "nav": nav_sample(1.0),
            "prearm": prearm_bits(http("/api/owner-diagnostics")),
            "service": http("/api/service/status"),
            "stop": http("/api/production-stop"),
            "armed": http("/api/service/telemetry").get("armed"),
        }
    }

    # Enter SERVICE
    try:
        result["enter"] = http(
            "/api/service/enter",
            body={"actor_id": 44, "actor": "day44-visodom-tx", "request_id": "visodom-svc-enter"},
        )
    except Exception as exc:
        result["enter"] = {"error": type(exc).__name__, "detail": str(exc)}
    time.sleep(0.5)
    in_svc = bool((http("/api/service/status") or {}).get("service_mode"))
    result["in_service"] = {
        "service": http("/api/service/status"),
        "entered": in_svc,
        "nav_samples": [],
        "prearm_samples": [],
    }

    healthy_streak = 0
    if in_svc:
        for _ in range(6):
            nav = nav_sample(1.0)
            pre = prearm_bits(http("/api/owner-diagnostics"))
            result["in_service"]["nav_samples"].append(nav)
            result["in_service"]["prearm_samples"].append(pre)
            recent_bad = any(
                "VisOdom: not healthy" in str(t.get("text") or "")
                and float(t.get("age_s") or 999) < 3.0
                for t in pre.get("visodom_texts") or []
            )
            if (
                nav.get("tx_enabled") is True
                and nav.get("sent_delta", 0) > 0
                and nav.get("pose_fresh") is True
                and pre.get("prearm_check_healthy") is True
                and not recent_bad
            ):
                healthy_streak += 1
            else:
                healthy_streak = 0

    result["in_service"]["healthy_streak_end"] = healthy_streak
    result["in_service"]["visodom_ok"] = healthy_streak >= 2
    result["in_service"]["tx_stable"] = bool(result["in_service"]["nav_samples"]) and all(
        s.get("tx_enabled") is True and s.get("sent_delta", 0) > 0
        for s in result["in_service"]["nav_samples"]
    )

    result["probe_mt"] = None
    if args.probe_mt and result["in_service"]["visodom_ok"]:
        try:
            result["release"] = http("/api/bench/brakes/release", body={})
        except Exception as exc:
            result["release"] = {"error": type(exc).__name__, "detail": str(exc)}
        time.sleep(0.8)
        before_len = (
            len(JOURNAL.read_text(encoding="utf-8", errors="ignore").splitlines())
            if JOURNAL.exists()
            else 0
        )
        result["mt_request"] = http(
            "/api/bench/motor-test",
            body={"motor": "C", "throttle_pct": 5, "duration_s": 1, "use_pwm": False},
        )
        time.sleep(2.5)
        rows = journal_tail(200)
        interesting = [
            r
            for r in rows
            if r.get("kind")
            in (
                "MOTOR_TEST_TX",
                "COMMAND_ACK",
                "ARM_STATE",
                "SERVO_OUTPUT_RAW",
                "STATUSTEXT",
                "VESC_RTDATA",
            )
        ]
        tel = http("/api/service/telemetry")
        result["probe_mt"] = {
            "journal_interesting_tail": interesting[-40:],
            "telemetry": tel,
            "mt_status": http("/api/bench/motor-test/status"),
            "prearm_after": prearm_bits(http("/api/owner-diagnostics")),
            "journal_lines_before": before_len,
            "wheels": {"left": tel.get("left"), "right": tel.get("right")},
        }

    if in_svc or (http("/api/service/status") or {}).get("service_mode"):
        try:
            result["exit"] = http(
                "/api/service/exit",
                body={
                    "actor_id": 44,
                    "actor": "day44-visodom-tx",
                    "request_id": "visodom-svc-exit",
                },
            )
        except Exception as exc:
            result["exit"] = {"error": type(exc).__name__, "detail": str(exc)}
        time.sleep(0.5)
    result["after_exit"] = {
        "service": http("/api/service/status"),
        "stop": http("/api/production-stop"),
        "armed": http("/api/service/telemetry").get("armed"),
        "nav": nav_sample(1.0),
        "prearm": prearm_bits(http("/api/owner-diagnostics")),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    summary = {
        "entered": result["in_service"].get("entered"),
        "tx_stable_in_service": result["in_service"].get("tx_stable"),
        "visodom_ok_in_service": result["in_service"].get("visodom_ok"),
        "healthy_streak": result["in_service"].get("healthy_streak_end"),
        "service_after": (result["after_exit"]["service"] or {}).get("service_mode"),
        "armed_after": result["after_exit"].get("armed"),
        "out": str(OUT),
    }
    print(json.dumps({"summary": summary, "result": result}, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
