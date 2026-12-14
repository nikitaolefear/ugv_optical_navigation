#!/usr/bin/env python3
"""Emergency Stage A fix: stop MT, snapshot, try RELEASE+KEEP to PWM~2000. No Motor Test."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

RESULT = Path("/tmp/day43-stage-a-fix.json")
KEEP_HELPER = Path("/home/ugvs2/day43-keep-lease.py")
KEEP_PID = Path("/home/ugvs2/day43-keep-lease.pid")


def http(method, url, data=None, timeout=10):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def brake_pwm():
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return diag.get("brake_pwm") or {}


def texts(n=25):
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
    if KEEP_PID.exists():
        try:
            os.kill(int(KEEP_PID.read_text(encoding="ascii").strip()), signal.SIGTERM)
        except OSError:
            pass
        try:
            KEEP_PID.unlink()
        except OSError:
            pass
    # also clear old /tmp keep if present
    for p in (Path("/tmp/day43-keep-lease.pid"),):
        if p.exists():
            try:
                os.kill(int(p.read_text(encoding="ascii").strip()), signal.SIGTERM)
            except OSError:
                pass
            try:
                p.unlink()
            except OSError:
                pass


def snapshot(tag):
    svc = http("GET", "http://127.0.0.1:8084/api/service/status")
    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    pwm = brake_pwm()
    mt = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
    return {
        "tag": tag,
        "service_mode": svc.get("service_mode"),
        "motor_test_active": svc.get("motor_test_active"),
        "suppress_cutoff_tx": svc.get("suppress_cutoff_tx"),
        "bench_enabled": svc.get("bench_enabled"),
        "stop_latch": prod.get("stop_latch"),
        "brake_release_phase": prod.get("brake_release"),
        "web_brake": prod.get("web_brake"),
        "pwm": {
            "servo5_raw_us": pwm.get("servo5_raw_us"),
            "servo6_raw_us": pwm.get("servo6_raw_us"),
            "brake_command": pwm.get("brake_command"),
            "mechanical_brake_state": pwm.get("mechanical_brake_state"),
        },
        "mt_pending": mt.get("pending"),
        "mt_last": mt.get("last"),
        "keep_pid_file": KEEP_PID.exists(),
    }


def start_keep(rid):
    KEEP_HELPER.write_text(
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
""",
        encoding="utf-8",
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
        ["/usr/bin/python3", str(KEEP_HELPER)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    KEEP_PID.write_text(str(proc.pid), encoding="ascii")
    return proc.pid


def main():
    result = {
        "operator_report": "brakes_physically_clamped",
        "motor_test_executed": False,
        "steps": [],
    }
    kill_keep()

    # 1) Unconditional stop of any MT / traction window
    try:
        stop = http(
            "POST",
            "http://127.0.0.1:8084/api/service/stop",
            {"emergency": True, "reason": "OPERATOR_BRAKES_CLAMPED"},
        )
        result["emergency_stop"] = stop
    except Exception as exc:
        result["emergency_stop_error"] = str(exc)

    result["snap_after_stop"] = snapshot("after_emergency_stop")
    print("SNAP_AFTER_STOP", json.dumps(result["snap_after_stop"], ensure_ascii=False), flush=True)

    # Ensure APPLY posture first (safe), then re-enter for RELEASE attempt
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
    except Exception as exc:
        result["apply_warn"] = str(exc)

    # Re-enter service for RELEASE (emergency exited service)
    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    result["enter"] = ent
    print("ENTER", ent.get("ok"), ent.get("service_mode"), flush=True)
    if not ent.get("ok"):
        result["blocker"] = f"ENTER_FAILED:{ent}"
        RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
        raise SystemExit(result["blocker"])

    # Ensure SERVICE=3 (install helper)
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        last = wait_done().get("last")
        result["steps"].append({"param_set": name, "ok": bool(last and last.get("ok"))})
    http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    wait_done(15)
    time.sleep(3.0)
    http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"request_id": str(uuid.uuid4()), "actor_id": 43},
    )

    # Wait Owner ready
    ready = False
    hold_rx = False
    last_snap = None
    interesting = []
    deadline = time.time() + 40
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
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
            if t and any(k in t for k in ("UGVB", "WEB_MANUAL", "Invalid", "Configure", "Lua", "Script")):
                if t not in interesting:
                    interesting.append(t)
        print("POLL", last_snap, "hold_rx", hold_rx, flush=True)
        if (
            prod.get("brake_release") == "BENCH_READY"
            and wb.get("mode") == "WEB_MANUAL"
            and wb.get("ready_blocker") in (None, "")
            and wb.get("release_blocker") in (None, "")
        ):
            ready = True
            if hold_rx or (time.time() + 10) >= deadline:
                break
        time.sleep(0.5)

    result["web_ready"] = ready
    result["lua_hold_rx"] = hold_rx
    result["web_snap"] = last_snap
    result["interesting_texts"] = interesting[-20:]
    if not ready:
        # stay safe: APPLY + exit
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
        result["blocker"] = f"NOT_READY_FOR_RELEASE:{last_snap}"
        result["snap_final"] = snapshot("final_not_ready")
        RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
        raise SystemExit(result["blocker"])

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
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
        result["blocker"] = f"RELEASE_BLOCKED:{rel}"
        result["snap_final"] = snapshot("final_release_blocked")
        RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
        raise SystemExit(result["blocker"])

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
        note = [t for t in texts(8) if t and ("REL_RX" in t or "HOLD_RX" in t or "WEB_MANUAL" in t)]
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "cmd": pwm.get("brake_command"),
                "phase": prod.get("brake_release"),
                "note": note,
            }
        )
        print("PWM", s5, s6, pwm.get("brake_command"), prod.get("brake_release"), note[-2:], flush=True)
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

    result["pwm_samples"] = samples[-12:]
    result["snap_final"] = snapshot("final")
    result["ok"] = ok
    result["release_telemetry_ok"] = ok
    result["motor_test_executed"] = False
    if ok:
        result["awaiting_operator_l_r"] = True
        result["ask_operator"] = (
            "Телеметрія: RELEASE (PWM~2000/2000). Підтвердіть фізичне відпускання "
            "ЛІВОГО і ПРАВОГО гальм. Якщо фізично ще затиснуті — повідомте (розбіжність). "
            "Motor Test НЕ запускався."
        )
        result["keep_running"] = True
        # leave KEEP + service entered for operator confirm
    else:
        # RELEASE did not clear APPLY — safe exit
        kill_keep()
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
        result["awaiting_operator_l_r"] = False
        result["blocker"] = "PWM_STILL_APPLY_AFTER_RELEASE"
        result["reason_clamped"] = (
            "Owner RELEASE був REQUESTED раніше без стійкого KEEP (permission на keep helper) "
            "або Lua не прийняла RESET без свіжого HOLD_RX — PWM лишився 999/999 APPLY."
        )
        result["snap_final"] = snapshot("final_failed")

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "ok": ok,
        "enter_ok": bool(ent.get("ok")),
        "release_state": (rel or {}).get("state"),
        "pwm": result["snap_final"]["pwm"],
        "service_mode": result["snap_final"]["service_mode"],
        "stop_latch": result["snap_final"]["stop_latch"],
        "keep_pid": result.get("keep_pid"),
        "motor_test_executed": False,
        "blocker": result.get("blocker"),
        "awaiting_operator_l_r": result.get("awaiting_operator_l_r"),
    }, ensure_ascii=False, indent=2), flush=True)
    if not ok:
        raise SystemExit(result["blocker"])


if __name__ == "__main__":
    main()
