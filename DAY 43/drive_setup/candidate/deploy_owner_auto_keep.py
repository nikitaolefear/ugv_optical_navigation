#!/usr/bin/env python3
"""Deploy Owner auto-KEEP, restart Owner, re-enter, RELEASE, prove hold without helper."""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

SRC = Path("/tmp/day43-service-mode")
PAYLOAD_STOP = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
RESULT = Path("/tmp/day43-owner-auto-keep.json")
KEEP_PID = Path("/home/ugvs2/day43-keep-lease.pid")


def http(method, url, data=None, timeout=10):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def wait_owner(timeout=45):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            d = http("GET", "http://127.0.0.1:8084/api/production-stop")
            if "stop_latch" in d:
                return d
        except Exception:
            pass
        time.sleep(0.5)
    raise SystemExit("OWNER_NOT_READY")


def brake_pwm():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {}


def texts(n=20):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [
        t.get("text")
        for t in (diag.get("statustext") or [])[-n:]
        if isinstance(t, dict) and t.get("text")
    ]


def kill_external_keep():
    if KEEP_PID.exists():
        try:
            os.kill(int(KEEP_PID.read_text(encoding="ascii").strip()), signal.SIGTERM)
        except OSError:
            pass
        try:
            KEEP_PID.unlink()
        except OSError:
            pass
    subprocess.call(
        ["pkill", "-f", "day43-keep-lease.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    result = {"motor_test_executed": False}
    kill_external_keep()

    for name, dst in (
        ("service_mode.py", "service_mode.py"),
        ("live_hold_runner.py", "hold_runner.py"),
    ):
        shutil.copy2(SRC / name, PAYLOAD_STOP / dst)
    result["deployed"] = True

    subprocess.check_call(["systemctl", "restart", "ugv-hmi.service"])
    wait_owner()
    time.sleep(2)

    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    result["enter"] = {"ok": ent.get("ok"), "service_mode": ent.get("service_mode")}
    if not ent.get("ok"):
        raise SystemExit("ENTER_FAILED")

    # Clean APPLY → HOLD_RX → RELEASE (Owner will auto-KEEP; no helper)
    http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"actor_id": 43, "request_id": str(uuid.uuid4())},
    )
    deadline = time.time() + 25
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        hold_rx = any(t.startswith("UGVB_HOLD_RX WEB_MANUAL") for t in texts(12))
        print("WAIT", prod.get("brake_release"), "hold_rx", hold_rx, flush=True)
        if (
            prod.get("brake_release") == "BENCH_READY"
            and not wb.get("release_blocker")
            and hold_rx
        ):
            break
        time.sleep(0.4)

    rid = str(uuid.uuid4())
    rel = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "actor_id": 43, "confirmed": True},
    )
    result["release"] = rel
    print("RELEASE", rel, flush=True)
    if rel.get("state") != "REQUESTED":
        raise SystemExit(f"RELEASE_BLOCKED:{rel}")

    # Explicitly kill any helper — Owner auto-KEEP must hold alone.
    kill_external_keep()
    time.sleep(0.5)

    samples = []
    ok = False
    stable = 0
    deadline = time.time() + 20
    while time.time() < deadline:
        pwm = brake_pwm()
        st = http("GET", "http://127.0.0.1:8084/api/service/status")
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "cmd": pwm.get("brake_command"),
                "release_keep_active": st.get("release_keep_active"),
                "keep_ok": st.get("release_keep_ok"),
            }
        )
        print(
            "HOLD",
            s5,
            s6,
            pwm.get("brake_command"),
            "auto_keep",
            st.get("release_keep_active"),
            st.get("release_keep_ok"),
            flush=True,
        )
        if (
            s5 == 2000
            and s6 == 2000
            and pwm.get("brake_command") == "RELEASE"
            and st.get("release_keep_active")
            and (st.get("release_keep_ok") or 0) >= 5
        ):
            stable += 1
            if stable >= 10:
                ok = True
                break
        else:
            stable = 0
        time.sleep(0.5)

    st = http("GET", "http://127.0.0.1:8084/api/service/status")
    pwm = brake_pwm()
    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    result.update(
        {
            "ok": ok,
            "samples": samples[-12:],
            "final": {
                "pwm": {
                    "s5": pwm.get("servo5_raw_us"),
                    "s6": pwm.get("servo6_raw_us"),
                    "cmd": pwm.get("brake_command"),
                },
                "service_mode": st.get("service_mode"),
                "release_keep_active": st.get("release_keep_active"),
                "release_keep_ok": st.get("release_keep_ok"),
                "stop_latch": prod.get("stop_latch"),
                "external_keep_pid_exists": KEEP_PID.exists(),
            },
            "motor_test_executed": False,
        }
    )
    if ok:
        result["awaiting_operator_l_r"] = True
        result["ask_operator"] = (
            "Телеметрія стабільно RELEASE 2000/2000 з Owner auto-KEEP (без зовнішнього helper). "
            "Підтвердіть фізичне відпускання ЛІВОГО і ПРАВОГО і що вони ЗАЛИШАЮТЬСЯ відпущеними. "
            "Motor Test НЕ запускався."
        )
        result["reason_reapply"] = (
            "Попередній повторний затиск: зовнішній KEEP process помер → Lua permit lease "
            "протух → APPLY. Зараз KEEP тримає Owner у SERVICE MODE."
        )
    else:
        result["blocker"] = "OWNER_AUTO_KEEP_DID_NOT_HOLD"
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    if not ok:
        raise SystemExit(result["blocker"])


if __name__ == "__main__":
    main()
