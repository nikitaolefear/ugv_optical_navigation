#!/usr/bin/env python3
"""Ensure WEB MANUAL RELEASE stays up for operator L/R physical confirm.

No Motor Test. No scripting restart unless Lua HOLD_RX is missing.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid

RESULT = "/tmp/day43-hold-release-confirm.json"
KEEP_PID = "/tmp/day43-keep-lease.pid"


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def wait_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")


def texts(n=20):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [
        t.get("text")
        for t in (diag.get("statustext") or [])[-n:]
        if isinstance(t, dict) and t.get("text")
    ]


def brake_pwm():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {}


def kill_keep():
    path = KEEP_PID
    if not os.path.exists(path):
        return
    try:
        os.kill(int(open(path, encoding="ascii").read().strip()), signal.SIGTERM)
    except OSError:
        pass


def start_keep(rid):
    helper = "/tmp/day43-keep-lease.py"
    open(helper, "w", encoding="utf-8").write(
        f"""#!/usr/bin/env python3
import json, time, urllib.request
RID = {rid!r}
while True:
    body = json.dumps({{"request_id": RID, "actor_id": 43, "actor": "day43-bench"}}).encode()
    req = urllib.request.Request(
        "http://127.0.0.1:8084/api/bench/brakes/keep", data=body, method="POST"
    )
    req.add_header("Content-Type", "application/json")
    try:
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:
        pass
    time.sleep(0.1)
"""
    )
    for _ in range(8):
        try:
            http(
                "POST",
                "http://127.0.0.1:8084/api/bench/brakes/keep",
                {"request_id": rid, "actor_id": 43, "actor": "day43-bench"},
            )
        except Exception:
            pass
        time.sleep(0.05)
    proc = subprocess.Popen(
        ["/usr/bin/python3", helper],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    open(KEEP_PID, "w", encoding="ascii").write(str(proc.pid))
    return proc.pid


def main():
    kill_keep()
    result = {"motor_test": False}
    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    pwm = brake_pwm()
    print("START", prod.get("brake_release"), pwm, flush=True)

    # Ensure service params without restart if already receiving WEB MANUAL HOLD.
    hold_rx = any(t.startswith("UGVB_HOLD_RX WEB_MANUAL") for t in texts())
    if not hold_rx:
        for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
            http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
            print("SET", name, wait_done().get("last"), flush=True)
        http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
        print("RESTART", wait_done(15).get("last"), flush=True)
        time.sleep(2.0)
        http(
            "POST",
            "http://127.0.0.1:8084/api/bench/brakes/apply",
            {"request_id": str(uuid.uuid4())},
        )

    deadline = time.time() + 40
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        hold_rx = any(t.startswith("UGVB_HOLD_RX WEB_MANUAL") for t in texts(12))
        print(
            "WAIT",
            prod.get("brake_release"),
            wb.get("release_blocker"),
            "hold_rx",
            hold_rx,
            flush=True,
        )
        if (
            prod.get("brake_release") == "BENCH_READY"
            and wb.get("mode") == "WEB_MANUAL"
            and not wb.get("release_blocker")
            and hold_rx
        ):
            break
        # Already releasing with PWM out of APPLY — just attach KEEP.
        pwm = brake_pwm()
        if (
            prod.get("brake_release") == "BENCH_RELEASE"
            and pwm.get("servo5_raw_us") not in (None, 999)
            and pwm.get("servo6_raw_us") not in (None, 999)
        ):
            rid = ((wb.get("permit") if isinstance(wb.get("permit"), str) else None)
                   or str(uuid.uuid4()))
            # Cannot recover old request_id easily; request fresh RELEASE if needed.
            break
        time.sleep(0.5)
    else:
        result["blocker"] = "NOT_READY"
        open(RESULT, "w", encoding="utf-8").write(json.dumps(result, indent=2))
        raise SystemExit(result["blocker"])

    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    pwm = brake_pwm()
    rid = None
    if prod.get("brake_release") != "BENCH_RELEASE" or pwm.get("servo5_raw_us") in (
        None,
        999,
    ):
        time.sleep(0.3)
        rid = str(uuid.uuid4())
        rel = http(
            "POST",
            "http://127.0.0.1:8084/api/bench/brakes/release",
            {"request_id": rid, "confirmed": True},
        )
        print("RELEASE", rel, flush=True)
        result["release"] = rel
        if rel.get("state") != "REQUESTED":
            result["blocker"] = f"RELEASE_BLOCKED:{rel}"
            open(RESULT, "w", encoding="utf-8").write(json.dumps(result, indent=2))
            raise SystemExit(result["blocker"])
    else:
        # Still in RELEASE but may have lost Lua permit — re-APPLY then RELEASE.
        http(
            "POST",
            "http://127.0.0.1:8084/api/bench/brakes/apply",
            {"request_id": str(uuid.uuid4())},
        )
        time.sleep(0.8)
        deadline = time.time() + 20
        while time.time() < deadline:
            prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
            wb = prod.get("web_brake") or {}
            hold_rx = any(t.startswith("UGVB_HOLD_RX WEB_MANUAL") for t in texts(10))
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
            {"request_id": rid, "confirmed": True},
        )
        print("RE_RELEASE", rel, flush=True)
        result["release"] = rel
        if rel.get("state") != "REQUESTED":
            result["blocker"] = f"RELEASE_BLOCKED:{rel}"
            open(RESULT, "w", encoding="utf-8").write(json.dumps(result, indent=2))
            raise SystemExit(result["blocker"])

    pid = start_keep(rid)
    samples = []
    ok = False
    deadline = time.time() + 12
    while time.time() < deadline:
        pwm = brake_pwm()
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "cmd": pwm.get("brake_command"),
                "phase": prod.get("brake_release"),
            }
        )
        print("PWM", s5, s6, pwm.get("brake_command"), prod.get("brake_release"), flush=True)
        if s5 == 2000 and s6 == 2000 and pwm.get("brake_command") == "RELEASE":
            ok = True
            if len(samples) >= 8:
                break
        time.sleep(0.4)

    result.update(
        {
            "ok": ok,
            "keep_pid": pid,
            "samples": samples,
            "statustext_tail": texts(12),
            "awaiting_operator_l_r": ok,
        }
    )
    open(RESULT, "w", encoding="utf-8").write(json.dumps(result, indent=2, ensure_ascii=False))
    if not ok:
        raise SystemExit("PWM_NOT_STABLE_RELEASE")
    print("AWAITING_OPERATOR_L_R_CONFIRM keep_pid=", pid, flush=True)


if __name__ == "__main__":
    main()
