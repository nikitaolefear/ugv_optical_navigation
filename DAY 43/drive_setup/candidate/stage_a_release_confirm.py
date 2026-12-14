#!/usr/bin/env python3
"""DAY43 Stage A: enter SERVICE MODE + RELEASE + PWM confirm. No Motor Test.

PWM is the acceptance signal (~2000/2000). STATUSTEXT HOLD_RX is logged but
not required if Owner reports BENCH_READY and RELEASE is accepted.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid

RESULT = "/tmp/day43-stage-a-release.json"
KEEP_PID = "/tmp/day43-keep-lease.pid"


def http(method, url, data=None, timeout=10):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def brake_pwm():
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    bp = diag.get("brake_pwm") or {}
    if isinstance(bp, dict) and ("servo5_raw_us" in bp or "servo6_raw_us" in bp):
        return bp
    try:
        tel = http("GET", "http://127.0.0.1:8082/api/telemetry")
    except Exception:
        return {}
    nested = tel.get("brake_pwm")
    return nested if isinstance(nested, dict) else {}


def texts(n=30):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [
        t.get("text")
        for t in (diag.get("statustext") or [])[-n:]
        if isinstance(t, dict) and t.get("text")
    ]


def wait_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")


def kill_keep():
    if not os.path.exists(KEEP_PID):
        return
    try:
        os.kill(int(open(KEEP_PID, encoding="ascii").read().strip()), signal.SIGTERM)
    except OSError:
        pass
    try:
        os.remove(KEEP_PID)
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
    time.sleep(0.12)
"""
    )
    for _ in range(10):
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


def safe_apply_exit(result, reason):
    kill_keep()
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
    except Exception as exc:
        result["apply_on_fail"] = str(exc)
    try:
        http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
    except Exception as exc:
        result["exit_on_fail"] = str(exc)
    result["blocker"] = reason
    result["motor_test_executed"] = False
    result["pwm_final"] = brake_pwm()
    result["service_status"] = http("GET", "http://127.0.0.1:8084/api/service/status")
    open(RESULT, "w", encoding="utf-8").write(
        json.dumps(result, indent=2, ensure_ascii=False)
    )
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    raise SystemExit(reason)


def main():
    kill_keep()
    result = {
        "stage": "A",
        "motor_test_executed": False,
        "awaiting_operator_l_r": False,
        "steps": [],
    }

    st0 = http("GET", "http://127.0.0.1:8084/api/service/status")
    result["status_before"] = st0
    result["pwm_before"] = brake_pwm()
    print(
        "STATUS_BEFORE",
        st0.get("service_mode"),
        result["pwm_before"].get("servo5_raw_us"),
        result["pwm_before"].get("servo6_raw_us"),
        flush=True,
    )

    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    result["enter"] = ent
    print("ENTER", ent.get("ok"), ent.get("service_mode"), flush=True)
    if not ent.get("ok") or not ent.get("service_mode"):
        safe_apply_exit(result, f"ENTER_FAILED:{ent}")

    # Ensure SERVICE=3 path (install helper; not required every enter after first).
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        last = wait_done().get("last")
        result["steps"].append({"param_set": name, "last": last})
        print("SET", name, last and last.get("ok"), flush=True)

    http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    last = wait_done(15).get("last")
    result["steps"].append({"scripting_restart": last})
    print("RESTART", last and last.get("ok"), flush=True)
    time.sleep(3.0)
    http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"request_id": str(uuid.uuid4()), "actor_id": 43},
    )

    # Wait Owner WEB MANUAL ready. Prefer HOLD_RX if visible; do not hard-fail without it.
    hold_rx = False
    ready = False
    last_snap = None
    interesting_seen = []
    deadline = time.time() + 35
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        last_snap = {
            "phase": prod.get("brake_release"),
            "ready_blocker": wb.get("ready_blocker"),
            "release_blocker": wb.get("release_blocker"),
            "mode": wb.get("mode"),
            "permit": wb.get("permit"),
        }
        for t in texts(20):
            if t not in interesting_seen and (
                "UGVB" in t
                or "WEB_MANUAL" in t
                or "Invalid" in t
                or "Script" in t
                or "Lua" in t
                or "Configure" in t
            ):
                interesting_seen.append(t)
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
        print("POLL", last_snap, "hold_rx", hold_rx, flush=True)
        if (
            prod.get("brake_release") == "BENCH_READY"
            and wb.get("mode") == "WEB_MANUAL"
            and wb.get("ready_blocker") in (None, "")
            and wb.get("release_blocker") in (None, "")
        ):
            ready = True
            # If HOLD_RX already seen, release immediately; else wait a bit more for it.
            if hold_rx or (time.time() + 8) >= deadline:
                break
        time.sleep(0.5)

    result["web_ready"] = ready
    result["lua_hold_rx"] = hold_rx
    result["web_snap"] = last_snap
    result["interesting_texts"] = interesting_seen[-20:]
    if not ready:
        safe_apply_exit(result, f"NOT_READY_FOR_RELEASE:snap={last_snap}")

    time.sleep(0.4)
    rid = str(uuid.uuid4())
    rel = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {
            "request_id": rid,
            "actor_id": 43,
            "actor": "day43-bench",
            "confirmed": True,
        },
    )
    result["release"] = rel
    print("RELEASE", rel, flush=True)
    if rel.get("state") != "REQUESTED":
        safe_apply_exit(result, f"RELEASE_BLOCKED:{rel}")

    pid = start_keep(rid)
    result["keep_pid"] = pid

    samples = []
    ok = False
    stable = 0
    deadline = time.time() + 30
    while time.time() < deadline:
        pwm = brake_pwm()
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        note = [
            t
            for t in texts(10)
            if t and ("REL_RX" in t or "HOLD_RX" in t or "WEB_MANUAL" in t)
        ]
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "cmd": pwm.get("brake_command"),
                "phase": prod.get("brake_release"),
                "note": note,
            }
        )
        print(
            "PWM",
            s5,
            s6,
            pwm.get("brake_command"),
            prod.get("brake_release"),
            note[-2:],
            flush=True,
        )
        if s5 == 2000 and s6 == 2000:
            stable += 1
            if stable >= 5:
                ok = True
                break
        elif s5 not in (None, 999) and s6 not in (None, 999) and s5 >= 1599 and s6 >= 1599:
            stable += 1
            if stable >= 8:
                ok = True
                break
        else:
            stable = 0
        time.sleep(0.25)

    result["pwm_samples"] = samples
    result["pwm_final"] = brake_pwm()
    result["production"] = http("GET", "http://127.0.0.1:8084/api/production-stop")
    result["service_status"] = http("GET", "http://127.0.0.1:8084/api/service/status")
    result["ok"] = ok
    result["awaiting_operator_l_r"] = ok
    result["motor_test_executed"] = False
    result["ask_operator"] = (
        "Підтвердіть фізичне відпускання ЛІВОГО і ПРАВОГО гальм. "
        "Motor Test C/D ще НЕ запускався і чекає на ваше наступне повідомлення."
    )
    open(RESULT, "w", encoding="utf-8").write(
        json.dumps(result, indent=2, ensure_ascii=False)
    )
    summary = {
        "ok": ok,
        "enter_ok": True,
        "hold_rx_seen": hold_rx,
        "pwm": {
            "servo5_raw_us": result["pwm_final"].get("servo5_raw_us"),
            "servo6_raw_us": result["pwm_final"].get("servo6_raw_us"),
            "brake_command": result["pwm_final"].get("brake_command"),
        },
        "service_mode": result["service_status"].get("service_mode"),
        "motor_test_executed": False,
        "awaiting_operator_l_r": ok,
        "keep_pid": pid,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    if not ok:
        safe_apply_exit(result, "PWM_NOT_STABLE_RELEASE")


if __name__ == "__main__":
    main()
