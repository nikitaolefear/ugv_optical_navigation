#!/usr/bin/env python3
"""Diagnose RELEASE drop and stabilize KEEP while SERVICE MODE active.

No Motor Test. Emergency STOP / GPIO still forces APPLY via existing paths.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

RESULT = Path("/tmp/day43-stabilize-release.json")
KEEP_HELPER = Path("/home/ugvs2/day43-keep-lease.py")
KEEP_PID = Path("/home/ugvs2/day43-keep-lease.pid")
KEEP_LOG = Path("/home/ugvs2/day43-keep-lease.log")


def http(method, url, data=None, timeout=10):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def brake_pwm():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {}


def texts(n=40):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [
        t.get("text")
        for t in (diag.get("statustext") or [])[-n:]
        if isinstance(t, dict) and t.get("text")
    ]


def snapshot(tag):
    svc = http("GET", "http://127.0.0.1:8084/api/service/status")
    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    pwm = brake_pwm()
    keep_alive = False
    keep_pid = None
    if KEEP_PID.exists():
        try:
            keep_pid = int(KEEP_PID.read_text(encoding="ascii").strip())
            os.kill(keep_pid, 0)
            keep_alive = True
        except OSError:
            keep_alive = False
    return {
        "tag": tag,
        "service_mode": svc.get("service_mode"),
        "motor_test_active": svc.get("motor_test_active"),
        "suppress_cutoff_tx": svc.get("suppress_cutoff_tx"),
        "last_stop_reason": svc.get("last_stop_reason"),
        "stop_latch": prod.get("stop_latch"),
        "phase": prod.get("brake_release"),
        "web_brake": prod.get("web_brake"),
        "pwm": {
            "s5": pwm.get("servo5_raw_us"),
            "s6": pwm.get("servo6_raw_us"),
            "cmd": pwm.get("brake_command"),
        },
        "keep_pid": keep_pid,
        "keep_alive": keep_alive,
    }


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
    # also kill any stray helpers
    subprocess.call(["pkill", "-f", "day43-keep-lease.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def start_keep(rid):
    """Robust KEEP: log errors, restart-friendly, 100ms period << Lua permit_lease 2000ms."""
    KEEP_HELPER.write_text(
        f"""#!/usr/bin/env python3
import json, time, traceback, urllib.request
from pathlib import Path
RID = {rid!r}
LOG = Path({str(KEEP_LOG)!r})
FAILS = 0
while True:
    try:
        body = json.dumps({{"request_id": RID, "actor_id": 43, "actor": "day43-bench"}}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:8084/api/bench/brakes/keep", data=body, method="POST"
        )
        req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = resp.read().decode() or "{{}}"
        # Soft-check: if service inactive, exit (Owner should APPLY on exit).
        try:
            st = json.loads(data)
            if st.get("ok") is False and st.get("reason") == "SERVICE_MODE_INACTIVE":
                LOG.write_text("SERVICE_MODE_INACTIVE\\n", encoding="utf-8")
                break
        except Exception:
            pass
        FAILS = 0
    except Exception as exc:
        FAILS += 1
        with LOG.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + repr(exc) + "\\n")
            if FAILS <= 3:
                f.write(traceback.format_exc() + "\\n")
    time.sleep(0.10)
""",
        encoding="utf-8",
    )
    if KEEP_LOG.exists():
        KEEP_LOG.unlink()
    KEEP_LOG.write_text("start\\n", encoding="utf-8")
    # Burst KEEP before background loop
    for _ in range(12):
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


def ensure_service_entered(result):
    st = http("GET", "http://127.0.0.1:8084/api/service/status")
    if st.get("service_mode"):
        return st
    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    result["reenter"] = ent
    return ent


def main():
    result = {
        "motor_test_executed": False,
        "operator": "release_then_reapplied",
        "steps": [],
    }
    snap0 = snapshot("now")
    result["snap0"] = snap0
    print("SNAP0", json.dumps(snap0, ensure_ascii=False), flush=True)

    # Owner journal tail (best-effort)
    journal = Path("/home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl")
    if journal.is_file():
        try:
            lines = journal.read_text(encoding="utf-8", errors="replace").splitlines()[-30:]
            result["journal_tail"] = lines
        except Exception as exc:
            result["journal_error"] = str(exc)

    interesting = [
        t
        for t in texts(40)
        if t
        and any(
            k in t
            for k in (
                "UGVB",
                "WEB_MANUAL",
                "Script",
                "Lua",
                "HOLD",
                "REL",
                "STOP",
            )
        )
    ]
    result["statustext"] = interesting[-25:]

    # Diagnose likely cause from snap0
    causes = []
    if not snap0["keep_alive"]:
        causes.append("KEEP_PROCESS_DEAD")
    if not snap0["service_mode"]:
        causes.append("SERVICE_MODE_INACTIVE")
    if snap0["pwm"]["cmd"] == "APPLY" or snap0["pwm"]["s5"] == 999:
        causes.append("PWM_BACK_TO_APPLY")
    if snap0.get("last_stop_reason"):
        causes.append(f"LAST_STOP:{snap0['last_stop_reason']}")
    result["diagnosed_causes"] = causes

    # Stabilize: ensure SERVICE MODE, APPLY then fresh RELEASE+KEEP, hold 15s sampling
    kill_keep()
    ensure_service_entered(result)

    # Wait ready
    ready = False
    hold_rx = False
    deadline = time.time() + 25
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        for t in texts(15):
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
        phase = prod.get("brake_release")
        print("WAIT", phase, wb.get("release_blocker"), "hold_rx", hold_rx, flush=True)
        if (
            phase in ("BENCH_READY", "BENCH_RELEASE")
            and wb.get("mode") == "WEB_MANUAL"
            and not wb.get("release_blocker")
        ):
            # If already releasing but PWM dropped, re-APPLY then RELEASE for clean lease.
            ready = True
            break
        time.sleep(0.4)
    result["hold_rx_before"] = hold_rx

    # Clean lease: APPLY then RELEASE (DAY31 sequence needs fresh HOLD then RESET)
    if snap0["pwm"]["s5"] != 2000 or snap0["pwm"]["s6"] != 2000 or not snap0["keep_alive"]:
        http(
            "POST",
            "http://127.0.0.1:8084/api/bench/brakes/apply",
            {"actor_id": 43, "request_id": str(uuid.uuid4())},
        )
        time.sleep(0.8)
        # wait HOLD_RX / READY
        deadline = time.time() + 20
        while time.time() < deadline:
            prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
            wb = prod.get("web_brake") or {}
            hold_rx = any(t.startswith("UGVB_HOLD_RX WEB_MANUAL") for t in texts(12))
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
        result["blocker"] = f"RELEASE_BLOCKED:{rel}"
        result["snap_final"] = snapshot("final_blocked")
        RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
        raise SystemExit(result["blocker"])

    pid = start_keep(rid)
    result["keep_pid"] = pid

    # Hold verification: sample ≥12s, require stable 2000/2000
    samples = []
    ok = False
    stable = 0
    deadline = time.time() + 18
    while time.time() < deadline:
        snap = snapshot("sample")
        s5, s6 = snap["pwm"]["s5"], snap["pwm"]["s6"]
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "cmd": snap["pwm"]["cmd"],
                "phase": snap["phase"],
                "keep_alive": snap["keep_alive"],
                "service_mode": snap["service_mode"],
            }
        )
        print(
            "HOLD",
            s5,
            s6,
            snap["pwm"]["cmd"],
            "keep",
            snap["keep_alive"],
            "svc",
            snap["service_mode"],
            flush=True,
        )
        if (
            s5 == 2000
            and s6 == 2000
            and snap["pwm"]["cmd"] == "RELEASE"
            and snap["keep_alive"]
            and snap["service_mode"]
        ):
            stable += 1
            if stable >= 10:
                ok = True
                # continue sampling a bit more to prove hold, then break after 10 stable
                if stable >= 12:
                    break
        else:
            stable = 0
        time.sleep(0.5)

    result["samples"] = samples
    result["snap_final"] = snapshot("final")
    result["ok"] = ok
    result["motor_test_executed"] = False
    result["keep_log_tail"] = (
        KEEP_LOG.read_text(encoding="utf-8", errors="replace")[-800:]
        if KEEP_LOG.exists()
        else ""
    )

    if ok:
        result["awaiting_operator_l_r"] = True
        result["ask_operator"] = (
            "Телеметрія стабільно RELEASE 2000/2000 з живим KEEP. "
            "Підтвердіть фізичне відпускання ЛІВОГО і ПРАВОГО і що вони ЗАЛИШАЮТЬСЯ відпущеними. "
            "Motor Test НЕ запускався."
        )
        result["reason_reapply"] = (
            "Попередній KEEP process ймовірно впав або permit lease протух "
            f"({', '.join(causes) or 'KEEP_DEAD_OR_LEASE_TIMEOUT'}) — Lua повернула APPLY. "
            "Новий KEEP @100ms утримує lease поки SERVICE MODE активний."
        )
    else:
        # leave safe APPLY if we cannot hold
        kill_keep()
        try:
            http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
            http("POST", "http://127.0.0.1:8084/api/service/exit", {"actor_id": 43})
        except Exception as exc:
            result["safe_exit_error"] = str(exc)
        result["awaiting_operator_l_r"] = False
        result["blocker"] = "CANNOT_HOLD_RELEASE_PWM"
        result["snap_final"] = snapshot("final_failed")

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {
        "ok": ok,
        "causes_at_start": causes,
        "pwm": result["snap_final"]["pwm"],
        "keep_alive": result["snap_final"]["keep_alive"],
        "service_mode": result["snap_final"]["service_mode"],
        "stop_latch": result["snap_final"]["stop_latch"],
        "motor_test_executed": False,
        "awaiting_operator_l_r": result.get("awaiting_operator_l_r"),
        "blocker": result.get("blocker"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    if not ok:
        raise SystemExit(result["blocker"])


if __name__ == "__main__":
    main()
