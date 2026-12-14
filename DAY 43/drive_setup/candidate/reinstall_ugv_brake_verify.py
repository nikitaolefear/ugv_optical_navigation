#!/usr/bin/env python3
"""Proper MAVFTP put+process_ftp_reply restore of ugv_brake.lua, then Stage A RELEASE."""
from __future__ import annotations

import hashlib
import json
import os
import signal
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
SRC = Path("/var/lib/ugv-day43-service3-lua/pre-swap-494bdf78.lua")
FIXED = Path("/tmp/day43-service-mode/ugv_brake_service3.lua")
STAGING = Path("/tmp/day43-reinstall-ugv_brake.lua")
BACKUP_DIR = Path("/var/lib/ugv-day43-service-mode")
RESULT = Path("/tmp/day43-reinstall-verify-release.json")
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


def texts(n=30):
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


def check(reply, label="ftp"):
    if getattr(reply, "error_code", 1) != 0:
        raise RuntimeError(f"{label} failed: {reply}")


def download(ftp, remote, output: Path):
    output.unlink(missing_ok=True)
    check(ftp.cmd_get([remote, str(output)]), "cmd_get")
    check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "OpenFileRO")
    return output.read_bytes()


def upload(ftp, local: Path, remote, scratch: Path):
    check(ftp.cmd_put([str(local), remote]), "cmd_put")
    check(ftp.process_ftp_reply("CreateFile", timeout=20), "CreateFile")
    got = download(ftp, remote, scratch)
    if got != local.read_bytes():
        raise RuntimeError("MAVFTP readback mismatch")


def stop_serial():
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


def install_lua(path: Path):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    connection = mavutil.mavlink_connection(
        PORT, baud=115200, source_system=255, source_component=190, autoreconnect=False
    )
    meta = {"src": str(path), "sha256": digest, "bytes": len(data)}
    try:
        connection.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(connection, 1, 1)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "readback"
            # Try backup existing if present
            try:
                existing = download(ftp, ACTIVE, Path(tmp) / "existing.lua")
                bak = BACKUP_DIR / f"pre-reinstall-{uuid.uuid4().hex[:8]}.lua"
                bak.write_bytes(existing)
                meta["backed_up"] = str(bak)
            except Exception as exc:
                meta["existing_missing"] = repr(exc)
            upload(ftp, path, ACTIVE, scratch)
            verified = download(ftp, ACTIVE, Path(tmp) / "verify.lua")
            meta["verified_sha256"] = hashlib.sha256(verified).hexdigest()
            meta["verified_ok"] = meta["verified_sha256"] == digest
        return meta
    finally:
        connection.close()


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    result = {
        "motor_test_executed": False,
        "root_cause": "FC_MISSING_ugv_brake.lua_due_to_incomplete_MAVFTP_put",
    }
    kill_keep()

    # Prefer fixed SERVICE MODE lua if it has the brake-APPLY fix.
    if FIXED.is_file():
        text = FIXED.read_text(encoding="utf-8", errors="replace")
        if "must NOT force" in text and "UGVWEBMAN1" in text:
            shutil.copy2(FIXED, STAGING)
            result["lua_choice"] = "fixed_service_mode"
        else:
            shutil.copy2(SRC, STAGING)
            result["lua_choice"] = "known_release"
    else:
        shutil.copy2(SRC, STAGING)
        result["lua_choice"] = "known_release"

    try:
        wait_owner(8)
        http(
            "POST",
            "http://127.0.0.1:8084/api/service/stop",
            {"emergency": True, "reason": "REINSTALL_LUA"},
        )
    except Exception:
        pass

    stop_serial()
    result["install"] = install_lua(STAGING)
    print("INSTALL", result["install"], flush=True)
    if not result["install"].get("verified_ok"):
        raise SystemExit("VERIFY_FAILED")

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
    time.sleep(4)
    http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"actor_id": 43, "request_id": str(uuid.uuid4())},
    )

    hold_rx = False
    ready = False
    interesting = []
    deadline = time.time() + 55
    while time.time() < deadline:
        prod = http("GET", "http://127.0.0.1:8084/api/production-stop")
        wb = prod.get("web_brake") or {}
        for t in texts(30):
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
            if t and any(k in t for k in ("UGVB", "Lua", "Script", "Invalid", "Configure")):
                if t not in interesting:
                    interesting.append(t)
        print("POLL", prod.get("brake_release"), "hold_rx", hold_rx, interesting[-2:], flush=True)
        if (
            prod.get("brake_release") == "BENCH_READY"
            and wb.get("mode") == "WEB_MANUAL"
            and not wb.get("release_blocker")
            and not wb.get("ready_blocker")
        ):
            ready = True
            if hold_rx or time.time() + 8 >= deadline:
                break
        time.sleep(0.5)
    result["hold_rx"] = hold_rx
    result["ready"] = ready
    result["interesting"] = interesting[-20:]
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
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        note = [t for t in texts(8) if t and ("REL_RX" in t or "HOLD_RX" in t)]
        samples.append({"s5": s5, "s6": s6, "cmd": pwm.get("brake_command"), "note": note})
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
            "Телеметрія RELEASE ~2000/2000. Підтвердіть фізичне відпускання ЛІВОГО і ПРАВОГО. "
            "Якщо фізично затиснуті — розбіжність. Motor Test НЕ запускався."
        )
    else:
        kill_keep()
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        result["awaiting_operator_l_r"] = False
        result["blocker"] = "PWM_STILL_APPLY"
        result["final"]["service_mode"] = http(
            "GET", "http://127.0.0.1:8084/api/service/status"
        ).get("service_mode")

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)
    if not ok:
        raise SystemExit(result.get("blocker") or "FAIL")


if __name__ == "__main__":
    main()
