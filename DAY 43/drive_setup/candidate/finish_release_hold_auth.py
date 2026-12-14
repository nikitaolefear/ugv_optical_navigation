#!/usr/bin/env python3
"""After SERVICE=3 Lua install: wait WEB READY, RELEASE, KEEP for L/R confirm."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid

RESULT = "/tmp/day43-finish-hold-auth.json"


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


def brake_pwm():
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    bp = diag.get("brake_pwm") or {}
    if isinstance(bp, dict) and ("servo5_raw_us" in bp or "servo6_raw_us" in bp):
        return bp
    try:
        tel = http("GET", "http://127.0.0.1:8082/api/telemetry")
    except Exception:
        return {}
    if "servo5_raw_us" in tel:
        return tel
    nested = tel.get("brake_pwm")
    return nested if isinstance(nested, dict) else {}


def texts(n=12):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    out = [t.get("text") for t in (diag.get("statustext") or [])[-n:] if isinstance(t, dict)]
    return [t for t in out if t]


def main():
    result = {"motor_test": False, "steps": []}
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    params = diag.get("parameters") or {}
    interesting = {
        k: params.get(k)
        for k in (
            "UGVB_SERVICE",
            "UGVB_APPLY_ONLY",
            "UGVB_LINK",
            "UGVB_STEP",
            "UGVB_CH_APPLY",
            "UGVB_CH_RELEASE",
            "RC_OPTIONS",
        )
    }
    result["params_before"] = interesting
    print("PARAMS", json.dumps(interesting, ensure_ascii=False), flush=True)

    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        last = wait_done().get("last")
        result["steps"].append({"param_set": name, "last": last})
        print("SET", name, last, flush=True)

    http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    last = wait_done(15).get("last")
    result["steps"].append({"scripting_restart": last})
    print("RESTART", last, flush=True)
    time.sleep(2.5)
    http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"request_id": str(uuid.uuid4())},
    )

    ready = False
    hold_rx = False
    deadline = time.time() + 70
    last_snap = None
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
        interesting_texts = [
            t
            for t in texts(15)
            if ("WEB_MANUAL" in t or "Invalid" in t or "Scripting" in t or "REL_RX" in t)
        ]
        if any(t.startswith("UGVB_HOLD_RX WEB_MANUAL") for t in interesting_texts):
            hold_rx = True
        print("POLL", last_snap, "hold_rx", hold_rx, interesting_texts, flush=True)
        # Owner READY is not enough: Lua last_hold must be fresh or RESET is ignored.
        if (
            prod.get("brake_release") == "BENCH_READY"
            and wb.get("mode") == "WEB_MANUAL"
            and wb.get("ready_blocker") in (None, "")
            and wb.get("release_blocker") in (None, "")
            and hold_rx
        ):
            ready = True
            break
        time.sleep(0.5)

    result["web_ready"] = ready
    result["lua_hold_rx"] = hold_rx
    result["web_snap"] = last_snap
    if not ready:
        result["blocker"] = f"WEB_NOT_READY:{last_snap}:hold_rx={hold_rx}"
        open(RESULT, "w", encoding="utf-8").write(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(result["blocker"])

    # Brief settle so Lua last_hold is definitely inside hold_auth after READY.
    time.sleep(0.4)

    rid = str(uuid.uuid4())
    rel = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    result["release"] = rel
    print("RELEASE", rel, flush=True)
    if rel.get("state") != "REQUESTED":
        result["blocker"] = f"RELEASE_BLOCKED:{rel}"
        open(RESULT, "w", encoding="utf-8").write(json.dumps(result, ensure_ascii=False, indent=2))
        raise SystemExit(result["blocker"])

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
    # Immediate KEEP burst before helper so Lua last_permit never ages out.
    for _ in range(6):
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
    open("/tmp/day43-keep-lease.pid", "w", encoding="ascii").write(str(proc.pid))

    released = False
    stable = 0
    samples = []
    deadline = time.time() + 25
    while time.time() < deadline:
        pwm = brake_pwm()
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        note = [
            t
            for t in texts(8)
            if t and ("REL_RX" in t or "HOLD_RX" in t or "WEB_MANUAL" in t)
        ]
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "phase": prod.get("brake_release"),
                "cmd": pwm.get("brake_command"),
                "note": note,
            }
        )
        print("PWM", s5, s6, prod.get("brake_release"), note, flush=True)
        if s5 not in (None, 999) and s6 not in (None, 999):
            released = True
            stable += 1
            if stable >= 6 and s5 >= 1599 and s6 >= 1599:
                break
        else:
            stable = 0
        time.sleep(0.25)

    result["release_pwm"] = {
        "released": released,
        "samples": samples[-8:],
        "keep_pid": proc.pid,
    }
    result["final_texts"] = texts(20)
    result["ok"] = released
    open(RESULT, "w", encoding="utf-8").write(json.dumps(result, ensure_ascii=False, indent=2))
    print("RESULT", json.dumps(result["release_pwm"], ensure_ascii=False), flush=True)
    if not released:
        try:
            os.kill(proc.pid, signal.SIGTERM)
        except OSError:
            pass
        http(
            "POST",
            "http://127.0.0.1:8084/api/bench/brakes/apply",
            {"request_id": str(uuid.uuid4())},
        )
        raise SystemExit("PWM_STILL_APPLY")
    print("AWAITING_OPERATOR_L_R_CONFIRM keep_pid=", proc.pid, flush=True)


if __name__ == "__main__":
    main()
