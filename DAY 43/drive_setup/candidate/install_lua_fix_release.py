#!/usr/bin/env python3
"""Install fixed SERVICE MODE Lua (cutoff != force brake APPLY) and retry Stage A RELEASE."""
from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
CAND = Path("/tmp/day43-service-mode/ugv_brake_service3.lua")
BACKUP_DIR = Path("/var/lib/ugv-day43-service-mode")
RESULT = Path("/tmp/day43-stage-a-lua-fix.json")
KEEP_HELPER = Path("/home/ugvs2/day43-keep-lease.py")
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


def wait_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")


def brake_pwm():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics").get("brake_pwm") or {}


def texts(n=25):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [
        t.get("text")
        for t in (diag.get("statustext") or [])[-n:]
        if isinstance(t, dict) and t.get("text")
    ]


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


def start_keep(rid):
    KEEP_HELPER.write_text(
        f"""#!/usr/bin/env python3
import json, time, urllib.request
RID={rid!r}
while True:
    body=json.dumps({{"request_id":RID,"actor_id":43,"actor":"day43-bench"}}).encode()
    req=urllib.request.Request("http://127.0.0.1:8084/api/bench/brakes/keep",data=body,method="POST")
    req.add_header("Content-Type","application/json")
    try: urllib.request.urlopen(req,timeout=3).read()
    except Exception: pass
    time.sleep(0.12)
""",
        encoding="utf-8",
    )
    for _ in range(10):
        try:
            http(
                "POST",
                "http://127.0.0.1:8084/api/bench/brakes/keep",
                {"request_id": rid, "actor_id": 43},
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


def install_lua():
    data = CAND.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    connection = mavutil.mavlink_connection(PORT, baud=115200, source_system=255)
    try:
        connection.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(
            connection,
            target_system=connection.target_system,
            target_component=connection.target_component,
        )
        local_bak = BACKUP_DIR / "pixhawk-before-cutoff-apply-fix.lua"
        try:
            ftp.cmd_get([ACTIVE, str(local_bak)])
        except Exception as exc:
            print("backup_warn", exc, flush=True)
        remote_bak = f"{ACTIVE}.fix-{uuid.uuid4().hex[:8]}.bak"
        try:
            ftp.cmd_rename([ACTIVE, remote_bak])
        except Exception:
            remote_bak = None
        tmp = BACKUP_DIR / "upload-fix.lua"
        tmp.write_bytes(data)
        ftp.cmd_put([str(tmp), ACTIVE])
        return {
            "sha256": digest,
            "remote_bak": remote_bak,
            "local_bak": str(local_bak),
        }
    finally:
        connection.close()


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    if not CAND.is_file():
        raise SystemExit(f"missing {CAND}")
    result = {
        "motor_test_executed": False,
        "fix": "UGVSTOPC1_must_not_force_brake_APPLY",
    }
    kill_keep()

    # Stop any traction
    try:
        wait_owner(8)
        http(
            "POST",
            "http://127.0.0.1:8084/api/service/stop",
            {"emergency": True, "reason": "LUA_FIX_INSTALL"},
        )
    except Exception:
        pass

    subprocess.check_call(["systemctl", "stop", "ugv-hmi.service"])
    time.sleep(2)
    for _ in range(20):
        try:
            out = subprocess.check_output(["fuser", PORT], stderr=subprocess.DEVNULL, text=True)
            if not out.strip():
                break
        except subprocess.CalledProcessError:
            break
        time.sleep(0.5)

    result["lua"] = install_lua()
    print("LUA", result["lua"], flush=True)

    subprocess.check_call(["systemctl", "start", "ugv-hmi.service"])
    wait_owner()
    time.sleep(2)

    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    result["enter"] = {"ok": ent.get("ok"), "service_mode": ent.get("service_mode")}
    print("ENTER", result["enter"], flush=True)
    if not ent.get("ok"):
        raise SystemExit("ENTER_FAILED")

    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        wait_done()
    http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    wait_done(15)
    time.sleep(3)
    http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"actor_id": 43, "request_id": str(uuid.uuid4())},
    )

    hold_rx = False
    ready = False
    deadline = time.time() + 50
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        for t in texts(20):
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
        print(
            "POLL",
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
            and not wb.get("ready_blocker")
        ):
            ready = True
            if hold_rx or time.time() + 12 >= deadline:
                break
        time.sleep(0.5)
    result["hold_rx"] = hold_rx
    result["ready"] = ready
    if not ready:
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        result["blocker"] = "NOT_READY"
        RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        raise SystemExit("NOT_READY")

    rid = str(uuid.uuid4())
    rel = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "actor_id": 43, "confirmed": True},
    )
    result["release"] = rel
    print("RELEASE", rel, flush=True)
    if rel.get("state") != "REQUESTED":
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        result["blocker"] = f"RELEASE_BLOCKED:{rel}"
        RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        raise SystemExit(result["blocker"])

    pid = start_keep(rid)
    result["keep_pid"] = pid

    ok = False
    samples = []
    deadline = time.time() + 30
    while time.time() < deadline:
        pwm = brake_pwm()
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        note = [t for t in texts(8) if t and ("REL_RX" in t or "HOLD_RX" in t)]
        samples.append(
            {
                "s5": s5,
                "s6": s6,
                "cmd": pwm.get("brake_command"),
                "phase": prod.get("brake_release"),
                "note": note,
            }
        )
        print("PWM", s5, s6, pwm.get("brake_command"), note[-2:], flush=True)
        if s5 == 2000 and s6 == 2000:
            ok = True
            break
        time.sleep(0.25)

    pwm = brake_pwm()
    svc = http("GET", "http://127.0.0.1:8084/api/service/status")
    prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
    result["ok"] = ok
    result["pwm_samples"] = samples[-12:]
    result["final"] = {
        "pwm": {
            "servo5_raw_us": pwm.get("servo5_raw_us"),
            "servo6_raw_us": pwm.get("servo6_raw_us"),
            "brake_command": pwm.get("brake_command"),
        },
        "service_mode": svc.get("service_mode"),
        "stop_latch": prod.get("stop_latch"),
        "phase": prod.get("brake_release"),
        "keep_alive": KEEP_PID.exists(),
    }
    result["motor_test_executed"] = False
    if ok:
        result["awaiting_operator_l_r"] = True
        result["ask_operator"] = (
            "Телеметрія: RELEASE ~2000/2000. Підтвердіть фізичне відпускання "
            "ЛІВОГО і ПРАВОГО гальм. Якщо фізично затиснуті — розбіжність. "
            "Motor Test НЕ запускався."
        )
    else:
        kill_keep()
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        result["awaiting_operator_l_r"] = False
        result["blocker"] = "PWM_STILL_APPLY_AFTER_LUA_FIX"
        result["final"] = {
            "pwm": {
                "servo5_raw_us": brake_pwm().get("servo5_raw_us"),
                "servo6_raw_us": brake_pwm().get("servo6_raw_us"),
                "brake_command": brake_pwm().get("brake_command"),
            },
            "service_mode": http("GET", "http://127.0.0.1:8084/api/service/status").get(
                "service_mode"
            ),
            "stop_latch": http("GET", "http://127.0.0.1:8084/api/production-stop").get(
                "stop_latch"
            ),
        }

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    if not ok:
        raise SystemExit(result["blocker"])


if __name__ == "__main__":
    main()
