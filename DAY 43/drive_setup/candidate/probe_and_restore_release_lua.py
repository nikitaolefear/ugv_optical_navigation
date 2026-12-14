#!/usr/bin/env python3
"""Diagnose FC Lua/params; if SERVICE MODE Lua ignores RELEASE, restore last known SERVICE=3 RELEASE Lua.

Does NOT run Motor Test. Leaves APPLY+service exited unless RELEASE succeeds.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
RESULT = Path("/tmp/day43-release-blocker.json")
# Known-good SERVICE=3 WEB MANUAL that previously released to 2000/2000
CANDIDATES = [
    Path("/var/lib/ugv-day43-service3-lua/pre-swap-494bdf78.lua"),
    Path("/var/lib/ugv-day43-service3-lua/pre-swap-ca97c733.lua"),
    Path("/var/lib/ugv-day43-service3-lua/pre-swap-f8eecb29.lua"),
    Path("/tmp/day43-service-mode/ugv_brake_service3.lua"),
]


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


def texts(n=30):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [
        t.get("text")
        for t in (diag.get("statustext") or [])[-n:]
        if isinstance(t, dict) and t.get("text")
    ]


def stop_owner():
    subprocess.check_call(["systemctl", "stop", "ugv-hmi.service"])
    time.sleep(2)
    for _ in range(20):
        try:
            out = subprocess.check_output(["fuser", PORT], stderr=subprocess.DEVNULL, text=True)
            if not out.strip():
                return
        except subprocess.CalledProcessError:
            return
        time.sleep(0.5)
    raise RuntimeError("serial busy")


def start_owner():
    subprocess.check_call(["systemctl", "start", "ugv-hmi.service"])
    wait_owner()
    time.sleep(2)


def fc_probe_and_maybe_put(put_path: Path | None):
    out = {"put": None}
    connection = mavutil.mavlink_connection(PORT, baud=115200, source_system=255)
    try:
        connection.wait_heartbeat(timeout=10)
        # params
        params = {}
        for name in (
            "UGVB_LINK",
            "UGVB_STEP",
            "UGVB_SERVICE",
            "UGVB_APPLY_ONLY",
            "UGVB_L_APPLY",
            "UGVB_L_RELEASE",
            "UGVB_R_APPLY",
            "UGVB_R_RELEASE",
            "UGVB_CH_APPLY",
            "UGVB_CH_RELEASE",
            "SCR_ENABLE",
        ):
            connection.mav.param_request_read_send(
                connection.target_system,
                connection.target_component,
                name.encode("ascii"),
                -1,
            )
            msg = connection.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
            if msg is not None and msg.param_id.rstrip("\x00") == name:
                params[name] = float(msg.param_value)
            elif msg is not None:
                # some stacks return truncated id; still record
                params[name] = float(msg.param_value)
        out["fc_params"] = params

        ftp = mavftp.MAVFTP(
            connection,
            target_system=connection.target_system,
            target_component=connection.target_component,
        )
        local = Path("/tmp/day43-fc-ugv_brake.lua")
        try:
            ftp.cmd_get([ACTIVE, str(local)])
        except Exception as exc:
            out["ftp_get_error"] = repr(exc)
        if local.is_file():
            data = local.read_bytes()
            out["fc_sha256"] = hashlib.sha256(data).hexdigest()
            out["fc_bytes"] = len(data)
            out["fc_has_UGVSRVMT01"] = b"UGVSRVMT01" in data
            out["fc_has_UGVWEBMAN1"] = b"UGVWEBMAN1" in data
            out["fc_head"] = data[:200].decode("utf-8", errors="replace")

        if put_path is not None and put_path.is_file():
            remote_bak = f"{ACTIVE}.fix-{uuid.uuid4().hex[:8]}.bak"
            try:
                ftp.cmd_rename([ACTIVE, remote_bak])
                out["remote_bak"] = remote_bak
            except Exception as exc:
                out["rename_warn"] = repr(exc)
            ftp.cmd_put([str(put_path), ACTIVE])
            out["put"] = {
                "path": str(put_path),
                "sha256": hashlib.sha256(put_path.read_bytes()).hexdigest(),
            }
    finally:
        connection.close()
    return out


def pick_restore_candidate():
    for p in CANDIDATES:
        if not p.is_file():
            continue
        data = p.read_bytes()
        # Prefer SERVICE=3 WEB MANUAL without MT wire (known RELEASE), else with MT.
        text = data.decode("utf-8", errors="replace")
        if "UGVWEBMAN1" in text and "WEB_MANUAL" in text:
            return p, hashlib.sha256(data).hexdigest(), ("UGVSRVMT01" in text)
    return None, None, None


def try_release(result):
    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    result["enter"] = {"ok": ent.get("ok"), "service_mode": ent.get("service_mode")}
    if not ent.get("ok"):
        return False, "ENTER_FAILED"

    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        wait_done()
    http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    wait_done(15)
    time.sleep(3)
    http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43, "request_id": str(uuid.uuid4())})

    hold_rx = False
    ready = False
    deadline = time.time() + 45
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        for t in texts(20):
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
        print("POLL", prod.get("brake_release"), wb.get("release_blocker"), "hold_rx", hold_rx, flush=True)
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
        return False, "NOT_READY"

    rid = str(uuid.uuid4())
    rel = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "actor_id": 43, "confirmed": True},
    )
    result["release"] = rel
    if rel.get("state") != "REQUESTED":
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        return False, f"RELEASE_BLOCKED:{rel}"

    # KEEP helper in home dir
    helper = Path("/home/ugvs2/day43-keep-lease.py")
    pid_path = Path("/home/ugvs2/day43-keep-lease.pid")
    helper.write_text(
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
    for _ in range(8):
        try:
            http("POST", "http://127.0.0.1:8084/api/bench/brakes/keep", {"request_id": rid, "actor_id": 43})
        except Exception:
            pass
        time.sleep(0.05)
    proc = subprocess.Popen(
        ["/usr/bin/python3", str(helper)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    pid_path.write_text(str(proc.pid), encoding="ascii")
    result["keep_pid"] = proc.pid

    ok = False
    samples = []
    deadline = time.time() + 25
    while time.time() < deadline:
        pwm = brake_pwm()
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        samples.append({"s5": s5, "s6": s6, "cmd": pwm.get("brake_command")})
        print("PWM", s5, s6, pwm.get("brake_command"), flush=True)
        if s5 == 2000 and s6 == 2000:
            ok = True
            break
        time.sleep(0.3)
    result["pwm_samples"] = samples[-10:]
    result["pwm_final"] = brake_pwm()
    if not ok:
        # safe
        try:
            os.kill(proc.pid, 15)
        except OSError:
            pass
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        return False, "PWM_STILL_APPLY"
    return True, None


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    result = {
        "motor_test_executed": False,
        "operator_report": "brakes_physically_clamped",
    }
    # Ensure no MT
    try:
        start_owner()
    except SystemExit:
        start_owner()
    try:
        http("POST", "http://127.0.0.1:8084/api/service/stop", {"emergency": True, "reason": "DIAG"})
    except Exception:
        pass
    pwm0 = brake_pwm()
    svc0 = http("GET", "http://127.0.0.1:8084/api/service/status")
    prod0 = http("GET", "http://127.0.0.1:8084/api/production-stop")
    result["snap0"] = {
        "pwm": {
            "s5": pwm0.get("servo5_raw_us"),
            "s6": pwm0.get("servo6_raw_us"),
            "cmd": pwm0.get("brake_command"),
        },
        "service_mode": svc0.get("service_mode"),
        "stop_latch": prod0.get("stop_latch"),
        "phase": prod0.get("brake_release"),
    }
    print("SNAP0", result["snap0"], flush=True)

    cand, cand_sha, cand_has_mt = pick_restore_candidate()
    result["restore_candidate"] = {
        "path": str(cand) if cand else None,
        "sha256": cand_sha,
        "has_mt": cand_has_mt,
    }

    stop_owner()
    probe = fc_probe_and_maybe_put(None)
    result["probe_before"] = probe
    print("PROBE", json.dumps(probe.get("fc_params"), ensure_ascii=False), probe.get("fc_sha256"), flush=True)

    params = probe.get("fc_params") or {}
    link = params.get("UGVB_LINK")
    step = params.get("UGVB_STEP")
    blocker = None
    if link is None or link < 0:
        blocker = f"UGVB_LINK_UNCONFIGURED:{link}"
    if step is None or step <= 0:
        blocker = (blocker or "") + f"|UGVB_STEP_UNCONFIGURED:{step}"

    # If current Lua has MT and RELEASE fails pattern, restore known-good SERVICE=3 without requiring MT for Stage A.
    restore_used = False
    if cand is not None and (probe.get("fc_has_UGVSRVMT01") or blocker):
        # Put restore candidate (prefer non-MT if available among candidates)
        # Re-pick preferring non-MT
        non_mt = None
        for p in CANDIDATES:
            if p.is_file() and b"UGVWEBMAN1" in p.read_bytes() and b"UGVSRVMT01" not in p.read_bytes():
                non_mt = p
                break
        put = non_mt or cand
        probe2 = fc_probe_and_maybe_put(put)
        result["probe_restore"] = probe2
        restore_used = True
        print("RESTORED", put, flush=True)

    start_owner()
    ok, err = try_release(result)
    result["release_ok"] = ok
    result["blocker"] = err
    result["restore_used"] = restore_used
    if ok:
        result["awaiting_operator_l_r"] = True
        result["ask_operator"] = (
            "Телеметрія RELEASE PWM~2000/2000. Підтвердіть фізичне відпускання ЛІВОГО і ПРАВОГО. "
            "Motor Test НЕ запускався."
        )
    else:
        result["awaiting_operator_l_r"] = False
        result["reason_clamped"] = (
            "Фізично затиснуті узгоджується з PWM 999/999 APPLY. "
            "Owner RELEASE REQUESTED, але Lua не знімає APPLY (немає HOLD_RX / RESET ігнорується). "
            + (f"Параметри: {blocker}." if blocker else "")
        )

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    if not ok:
        raise SystemExit(err or "RELEASE_FAILED")


if __name__ == "__main__":
    main()
