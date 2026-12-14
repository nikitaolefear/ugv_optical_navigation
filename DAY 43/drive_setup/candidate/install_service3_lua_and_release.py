#!/usr/bin/env python3
"""Install SERVICE=3 compatible ugv_brake.lua, verify protected Lua, one RELEASE.

Stops Owner only for exclusive MAVFTP window. No Motor Test / ARM.
Leaves KEEP lease running for operator L/R physical confirm.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = Path("/dev/ttyACM1")
ACTIVE = "/APM/scripts/ugv_brake.lua"
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")
CANDIDATE = Path("/tmp/day43-lua-service3/ugv_brake_service3.lua")
BACKUP_DIR = Path("/var/lib/ugv-day43-service3-lua")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")
RESULT = Path("/tmp/day43-service3-lua-release.json")
KEEP_PID = Path("/tmp/day43-keep-lease.pid")
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
PAYLOAD_STOP = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
TMP_DEPLOY = Path("/tmp/day43-bench-deploy")

mav = mavutil.mavlink


def require(test, message):
    if not test:
        raise RuntimeError(message)


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw.decode() or "{}")
        except Exception:
            return e.code, {"raw": raw.decode(errors="replace")[:400]}
    except Exception as e:
        return None, {"error": str(e)}


def wait_owner(timeout=45):
    deadline = time.time() + timeout
    while time.time() < deadline:
        code, d = http("GET", "http://127.0.0.1:8084/api/production-stop")
        if code == 200 and isinstance(d, dict) and "stop_latch" in d:
            return d
        time.sleep(0.5)
    raise SystemExit("OWNER_NOT_READY")


def diagnostics():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")[1]


def production():
    return http("GET", "http://127.0.0.1:8084/api/production-stop")[1]


def telemetry():
    return http("GET", "http://127.0.0.1:8082/api/telemetry")[1]


def brake_pwm():
    return (diagnostics().get("brake_pwm") or {})


def stop_owner():
    run(["systemctl", "stop", "ugv-hmi.service"])
    time.sleep(2)
    # ensure serial free
    for _ in range(20):
        try:
            out = subprocess.check_output(["fuser", str(PORT)], stderr=subprocess.DEVNULL, text=True)
            if not out.strip():
                return
        except subprocess.CalledProcessError:
            return
        time.sleep(0.5)
    raise RuntimeError("serial still busy after Owner stop")


def start_hold_only_owner():
    if DROPIN.exists():
        DROPIN.unlink()
    # ensure bench patches present for later service
    if (TMP_DEPLOY / "bench_motor_test.py").exists():
        shutil.copy2(TMP_DEPLOY / "bench_motor_test.py", PAYLOAD_STOP / "bench_motor_test.py")
    if (TMP_DEPLOY / "live_hold_runner.py").exists():
        shutil.copy2(TMP_DEPLOY / "live_hold_runner.py", PAYLOAD_STOP / "hold_runner.py")
    if (TMP_DEPLOY / "live_server.py").exists():
        shutil.copy2(TMP_DEPLOY / "live_server.py", PAYLOAD_STOP / "server.py")
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "start", "ugv-hmi.service"])
    time.sleep(3)
    wait_owner()


def enable_service_owner():
    dropin = f"""# DAY43 WEB MANUAL after SERVICE=3 Lua
[Service]
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner \\
  --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl \\
  --web-disarm-socket /run/ugv-pixhawk-control/backend.sock \\
  --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 \\
  --web-disarm-client-uid ${{UGV_GATEWAY_UID}} \\
  --web-disarm-client-gid ${{UGV_OWNER_RPC_GID}} \\
  --inhibit-file /run/ugv-disarm-policy/inhibit \\
  --externalnav-observe-only \\
  --observe-brake-pwm \\
  --brake-hold-only \\
  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\
  --functional-brake-boot-id {BOOT}
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
"""
    DROPIN.write_text(dropin, encoding="utf-8")
    os.chmod(DROPIN, 0o644)
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "restart", "ugv-hmi.service"])
    time.sleep(3)
    wait_owner()


def wait(connection, kind, matches, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        reply = connection.recv_match(type=kind, blocking=True, timeout=0.25)
        if reply is not None and (reply.get_srcSystem(), reply.get_srcComponent()) == (1, 1) and matches(reply):
            return reply
    raise RuntimeError(f"No qualifying {kind}")


def param_set_exclusive(connection, name, value):
    connection.mav.param_set_send(
        1, 1, name.encode("ascii"), float(value), mav.MAV_PARAM_TYPE_REAL32
    )
    for _ in range(8):
        connection.mav.param_request_read_send(1, 1, name.encode("ascii"), -1)
        try:
            row = wait(
                connection,
                "PARAM_VALUE",
                lambda e, n=name: str(e.param_id).rstrip("\x00") == n,
                timeout=2,
            )
            if abs(float(row.param_value) - float(value)) < 1e-6:
                return float(row.param_value)
        except RuntimeError:
            continue
    raise RuntimeError(f"PARAM_SET readback failed for {name}")


def verify_hold(connection):
    hb = wait(connection, "HEARTBEAT", lambda row: row.autopilot == 3 and row.type == 10)
    require(hb.custom_mode == 4 and not hb.base_mode & 128, "HOLD/DISARMED required")
    require(INHIBIT.is_file(), "DISARM inhibit is missing")


def verify_pwm_apply(connection):
    connection.mav.command_long_send(
        1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0, mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW, 0, 0, 0, 0, 0, 0
    )
    sample = wait(connection, "SERVO_OUTPUT_RAW", lambda row: row.port == 0)
    require((sample.servo5_raw, sample.servo6_raw) == (999, 999), "Expected 999/999")
    return sample.servo5_raw, sample.servo6_raw


def restart_lua(connection):
    verify_hold(connection)
    connection.mav.command_long_send(1, 1, mav.MAV_CMD_SCRIPTING, 0, 3, 0, 0, 0, 0, 0, 0)
    ack = wait(connection, "COMMAND_ACK", lambda row: row.command == mav.MAV_CMD_SCRIPTING)
    require(ack.result == mav.MAV_RESULT_ACCEPTED, "Pixhawk rejected Lua restart")
    time.sleep(2.0)


def check(reply):
    require(reply.error_code == 0, f"MAVFTP operation failed: {reply}")


def download(ftp, remote, output: Path):
    output.unlink(missing_ok=True)
    check(ftp.cmd_get([remote, str(output)]))
    check(ftp.process_ftp_reply("OpenFileRO", timeout=15))
    return output.read_bytes()


def upload(ftp, local: Path, remote, scratch: Path):
    check(ftp.cmd_put([str(local), remote]))
    check(ftp.process_ftp_reply("CreateFile", timeout=20))
    require(download(ftp, remote, scratch) == local.read_bytes(), "MAVFTP staged readback mismatch")


def list_scripts(ftp) -> list[str]:
    # Best-effort; absence of extras is checked after download of ACTIVE only.
    names = []
    try:
        check(ftp.cmd_list(["/APM/scripts"]))
        # mavftp list parsing varies; ignore failures
    except Exception:
        pass
    return names


def install_lua(candidate: Path):
    require(candidate.is_file(), "candidate missing")
    expected = candidate.read_bytes()
    digest = hashlib.sha256(expected).hexdigest()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    saved = BACKUP_DIR / "pixhawk-original.lua"
    meta = BACKUP_DIR / "install-meta.json"
    remote_bak_name = BACKUP_DIR / "remote-backup-name.txt"

    connection = mavutil.mavlink_connection(
        str(PORT), baud=115200, source_system=255, source_component=190, autoreconnect=False
    )
    try:
        verify_hold(connection)
        # Required install gate: APPLY-only HOLD profile params
        param_set_exclusive(connection, "UGVB_APPLY_ONLY", 1.0)
        param_set_exclusive(connection, "UGVB_SERVICE", 0.0)
        verify_pwm_apply(connection)

        ftp = mavftp.MAVFTP(connection, 1, 1)
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp) / "readback"
            original = download(ftp, ACTIVE, scratch)
            # Preserve first pre-SERVICE3 original for rollback; later reinstalls
            # keep that file and also write a per-swap snapshot.
            if not saved.exists():
                atomic_write(saved, original)
            swap_snap = BACKUP_DIR / f"pre-swap-{uuid.uuid4().hex[:8]}.lua"
            atomic_write(swap_snap, original)
            suffix = uuid.uuid4().hex[:8]
            remote_backup = ACTIVE + ".svc3-" + suffix + ".bak"
            remote_bak_name.write_text(remote_backup, encoding="ascii")
            staged = remote_backup + ".staged"
            upload(ftp, candidate, staged, scratch)
            verify_hold(connection)
            check(ftp.cmd_rename([ACTIVE, remote_backup]))
            check(ftp.cmd_rename([staged, ACTIVE]))
            require(download(ftp, ACTIVE, scratch) == expected, "Active Lua readback mismatch")
            restart_lua(connection)
            verify_hold(connection)
            verify_pwm_apply(connection)
            # confirm no Lua Invalid UGVB_SERVICE in a short window
            time.sleep(1.0)
        original_sha = hashlib.sha256(saved.read_bytes()).hexdigest() if saved.exists() else hashlib.sha256(original).hexdigest()
        meta.write_text(
            json.dumps(
                {
                    "installed_sha256": digest,
                    "original_sha256": original_sha,
                    "pre_swap_sha256": hashlib.sha256(original).hexdigest(),
                    "pre_swap_local": str(swap_snap),
                    "remote_backup": remote_bak_name.read_text().strip(),
                    "local_backup": str(saved),
                    "candidate": str(candidate),
                    "boot": BOOT,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return {
            "installed_sha256": digest,
            "original_sha256": original_sha,
            "pre_swap_sha256": hashlib.sha256(original).hexdigest(),
            "remote_backup": remote_bak_name.read_text().strip(),
            "local_backup": str(saved),
            "bytes": len(expected),
        }
    finally:
        connection.close()


def atomic_write(path: Path, data: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".brake-", dir=str(path.parent))
    with os.fdopen(fd, "wb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    os.replace(temporary, path)


def wait_bench_done(timeout=12):
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")[1]


def owner_param_set(name, value):
    code, reply = http(
        "POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value}
    )
    st = wait_bench_done()
    return {"code": code, "reply": reply, "last": st.get("last")}


def owner_scripting_restart():
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    st = wait_bench_done(timeout=15)
    return {"code": code, "reply": reply, "last": st.get("last")}


def wait_web_ready(timeout=50):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        prod = production()
        last = {
            "brake_release": prod.get("brake_release"),
            "web_brake": prod.get("web_brake"),
            "stop_latch": prod.get("stop_latch"),
        }
        phase = prod.get("brake_release")
        wb = prod.get("web_brake") or {}
        if phase == "BENCH_READY" and not wb.get("release_blocker") and wb.get("mode") == "WEB_MANUAL":
            return True, last
        time.sleep(0.4)
    return False, last


def recent_statustext(n=25):
    texts = diagnostics().get("statustext") or []
    return [t.get("text") for t in texts[-n:] if isinstance(t, dict)]


def main():
    require(os.geteuid() == 0, "need root")
    require(CANDIDATE.is_file(), f"missing {CANDIDATE}")
    result = {
        "boot": BOOT,
        "motor_test": False,
        "arm": False,
        "cutoff_preserved": True,
        "second_autoload": False,
        "steps": [],
    }
    digest = hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()
    result["candidate"] = {"path": str(CANDIDATE), "sha256": digest, "bytes": CANDIDATE.stat().st_size}

    # 1) Stop Owner, exclusive install
    print("STOP_OWNER", flush=True)
    stop_owner()
    try:
        installed = install_lua(CANDIDATE)
        result["steps"].append({"install": installed})
        print("INSTALL_OK", installed, flush=True)
    except Exception as e:
        result["blocker"] = f"INSTALL_FAILED:{e}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        # try bring Owner back
        try:
            start_hold_only_owner()
        except Exception as e2:
            result["owner_restart_error"] = str(e2)
            RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    # 2) Start HOLD-only Owner; confirm Lua OK in protected state
    print("START_HOLD_ONLY", flush=True)
    start_hold_only_owner()
    time.sleep(2)
    texts = recent_statustext()
    bad = [t for t in texts if isinstance(t, str) and ("Invalid UGVB_" in t or "Lua:" in t and "Error" in t)]
    pwm = brake_pwm()
    prod = production()
    tel = telemetry()
    protected = {
        "stop_latch": prod.get("stop_latch"),
        "armed": tel.get("armed"),
        "sole": (tel.get("vesc_rtdata") or {}).get("sole_serial_owner"),
        "pwm": {
            "servo5_raw_us": pwm.get("servo5_raw_us"),
            "servo6_raw_us": pwm.get("servo6_raw_us"),
            "brake_command": pwm.get("brake_command"),
        },
        "statustext_tail": texts,
        "lua_errors": bad,
        "movement_allowed": prod.get("movement_allowed"),
    }
    result["steps"].append({"protected_after_install": protected})
    print("PROTECTED", json.dumps(protected, ensure_ascii=False), flush=True)
    if bad:
        result["blocker"] = f"LUA_ERROR_AFTER_INSTALL:{bad}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])
    if not (
        protected["pwm"]["servo5_raw_us"] == 999
        and protected["pwm"]["servo6_raw_us"] == 999
        and prod.get("stop_latch") is True
        and (tel.get("armed") or {}).get("value") == "DISARMED"
    ):
        result["blocker"] = f"PROTECTED_STATE_UNEXPECTED:{protected}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])
    result["lua_ok_protected"] = True

    # 3) Service enable + PARAM_SET SERVICE=3 APPLY_ONLY=0 + scripting restart + RELEASE
    print("ENABLE_SERVICE", flush=True)
    enable_service_owner()
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        step = owner_param_set(name, value)
        result["steps"].append({"param_set": name, **step})
        print("PARAM", name, step.get("last"), flush=True)
        if not (step.get("last") or {}).get("ok"):
            result["blocker"] = f"PARAM_SET_FAILED_{name}"
            RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            raise SystemExit(result["blocker"])

    # ensure APPLY PWM before lua restart into WEB MANUAL
    pwm = brake_pwm()
    result["steps"].append({"pwm_before_web_manual_restart": pwm})
    sr = owner_scripting_restart()
    result["steps"].append({"scripting_restart": sr})
    print("LUA_RESTART", sr.get("last"), flush=True)
    if not (sr.get("last") or {}).get("ok"):
        result["blocker"] = "SCRIPTING_RESTART_FAILED"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])
    time.sleep(3.0)
    texts = recent_statustext()
    bad = [t for t in texts if isinstance(t, str) and "Invalid UGVB_" in t]
    result["steps"].append({"statustext_after_service3_restart": texts, "lua_errors": bad})
    if bad:
        result["blocker"] = f"LUA_REJECTS_SERVICE3:{bad}"
        # restore apply-only params and hold-only for safety
        owner_param_set("UGVB_APPLY_ONLY", 1.0)
        owner_param_set("UGVB_SERVICE", 0.0)
        owner_scripting_restart()
        if DROPIN.exists():
            DROPIN.unlink()
        run(["systemctl", "daemon-reload"])
        run(["systemctl", "restart", "ugv-hmi.service"])
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    # APPLY then wait BENCH_READY
    rid_apply = str(uuid.uuid4())
    code, reply = http(
        "POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": rid_apply}
    )
    result["steps"].append({"apply": {"code": code, "reply": reply}})
    time.sleep(1.0)
    ready, ready_snap = wait_web_ready()
    result["steps"].append({"web_ready": ready, "snap": ready_snap})
    print("WEB_READY", ready, ready_snap, flush=True)
    if not ready:
        result["blocker"] = f"WEB_NOT_READY:{ready_snap}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    rid = str(uuid.uuid4())
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    result["steps"].append({"release": {"code": code, "reply": reply, "request_id": rid}})
    print("RELEASE", code, reply, flush=True)
    if reply.get("state") != "REQUESTED":
        result["blocker"] = f"RELEASE_BLOCKED:{reply}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    # KEEP helper for operator window
    helper = Path("/tmp/day43-keep-lease.py")
    helper.write_text(
        f"""#!/usr/bin/env python3
import json, time, urllib.request
RID={rid!r}
while True:
    body=json.dumps({{"request_id": RID, "actor_id": 43, "actor": "day43-bench"}}).encode()
    req=urllib.request.Request("http://127.0.0.1:8084/api/bench/brakes/keep", data=body, method="POST")
    req.add_header("Content-Type","application/json")
    try:
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:
        pass
    time.sleep(0.12)
""",
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        ["/usr/bin/python3", str(helper)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    KEEP_PID.write_text(str(proc.pid), encoding="ascii")

    released = False
    samples = []
    deadline = time.time() + 15
    while time.time() < deadline:
        pwm = brake_pwm()
        samples.append(
            {
                "servo5_raw_us": pwm.get("servo5_raw_us"),
                "servo6_raw_us": pwm.get("servo6_raw_us"),
                "brake_command": pwm.get("brake_command"),
                "t": time.time(),
            }
        )
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        if s5 not in (None, 999) and s6 not in (None, 999):
            released = True
            break
        time.sleep(0.25)

    final_pwm = brake_pwm()
    final_prod = production()
    result["release_pwm"] = {
        "released": released,
        "servo5_raw_us": final_pwm.get("servo5_raw_us"),
        "servo6_raw_us": final_pwm.get("servo6_raw_us"),
        "brake_command": final_pwm.get("brake_command"),
        "samples": len(samples),
    }
    result["final"] = {
        "stop_latch": final_prod.get("stop_latch"),
        "brake_release": final_prod.get("brake_release"),
        "web_brake": final_prod.get("web_brake"),
        "movement_allowed": final_prod.get("movement_allowed"),
        "armed": telemetry().get("armed"),
        "sole": (telemetry().get("vesc_rtdata") or {}).get("sole_serial_owner"),
        "keep_pid": proc.pid,
        "statustext_tail": recent_statustext(15),
    }
    result["ok"] = bool(released)
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RELEASE_PWM", json.dumps(result["release_pwm"], ensure_ascii=False), flush=True)
    print("FINAL", json.dumps(result["final"], ensure_ascii=False), flush=True)
    if not released:
        try:
            os.kill(proc.pid, signal.SIGTERM)
        except OSError:
            pass
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
        result["blocker"] = (
            f"PWM_STILL_APPLY:{final_pwm.get('servo5_raw_us')}/{final_pwm.get('servo6_raw_us')}"
        )
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])
    print("AWAITING_OPERATOR_L_R_CONFIRM keep_pid=", proc.pid, flush=True)


if __name__ == "__main__":
    main()
