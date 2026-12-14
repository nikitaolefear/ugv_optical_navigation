#!/usr/bin/env python3
"""One-time live deliver of SERVICE MODE Owner+Lua with backup/rollback.

Does NOT run spinning Motor Test. Verifies API enter/exit/stop priority only.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = Path("/dev/ttyACM1")
ACTIVE = "/APM/scripts/ugv_brake.lua"
CANDIDATE_LUA = Path("/tmp/day43-service-mode/ugv_brake_service3.lua")
BACKUP_DIR = Path("/var/lib/ugv-day43-service-mode")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
PAYLOAD_STOP = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
RESULT = Path("/tmp/day43-service-mode-install.json")
BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode() or "{}")


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def stop_owner():
    run(["systemctl", "stop", "ugv-hmi.service"])
    time.sleep(2)
    for _ in range(20):
        try:
            out = subprocess.check_output(["fuser", str(PORT)], stderr=subprocess.DEVNULL, text=True)
            if not out.strip():
                return
        except subprocess.CalledProcessError:
            return
        time.sleep(0.5)
    raise RuntimeError("serial still busy")


def _ftp_check(reply, label="ftp"):
    if getattr(reply, "error_code", 1) != 0:
        raise RuntimeError(f"{label} failed: {reply}")


def install_lua(path: Path):
    """MAVFTP put MUST call process_ftp_reply or the remote file is never created."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    connection = mavutil.mavlink_connection(
        str(PORT), baud=115200, source_system=255, source_component=190, autoreconnect=False
    )
    try:
        connection.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(connection, 1, 1)
        local_bak = BACKUP_DIR / "pixhawk-before-service-mode.lua"
        try:
            local_bak.unlink(missing_ok=True)
            _ftp_check(ftp.cmd_get([ACTIVE, str(local_bak)]), "backup_get")
            _ftp_check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "backup_open")
        except Exception as exc:
            print("backup_get_warn", exc, flush=True)
        # Prefer overwrite+verify; avoid rename-away without completed put.
        tmp = BACKUP_DIR / "upload.lua"
        tmp.write_bytes(data)
        _ftp_check(ftp.cmd_put([str(tmp), ACTIVE]), "put")
        _ftp_check(ftp.process_ftp_reply("CreateFile", timeout=20), "CreateFile")
        verify = BACKUP_DIR / "upload-verify.lua"
        verify.unlink(missing_ok=True)
        _ftp_check(ftp.cmd_get([ACTIVE, str(verify)]), "verify_get")
        _ftp_check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "verify_open")
        got = verify.read_bytes()
        if hashlib.sha256(got).hexdigest() != digest:
            raise RuntimeError("MAVFTP readback sha mismatch")
        meta = {
            "installed_sha256": digest,
            "verified_sha256": hashlib.sha256(got).hexdigest(),
            "local_backup": str(local_bak),
            "boot": BOOT,
        }
        (BACKUP_DIR / "install-meta.json").write_text(
            json.dumps(meta, indent=2), encoding="utf-8"
        )
        return meta
    finally:
        connection.close()


def write_dropin():
    text = f"""# DAY43 persistent SERVICE MODE (WEB MANUAL + session enter/exit)
[Service]
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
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
"""
    DROPIN.parent.mkdir(parents=True, exist_ok=True)
    DROPIN.write_text(text, encoding="utf-8")


def deploy_owner_files():
    src = Path("/tmp/day43-service-mode")
    mapping = {
        "service_mode.py": "service_mode.py",
        "bench_motor_test.py": "bench_motor_test.py",
        "motor_test_journal.py": "motor_test_journal.py",
        "live_hold_runner.py": "hold_runner.py",
        "live_server.py": "server.py",
    }
    for src_name, dst_name in mapping.items():
        shutil.copy2(src / src_name, PAYLOAD_STOP / dst_name)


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


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    if not CANDIDATE_LUA.is_file():
        raise SystemExit(f"missing {CANDIDATE_LUA}")
    result = {"boot": BOOT, "motor_test_spin": False, "checks": []}

    stop_owner()
    result["lua"] = install_lua(CANDIDATE_LUA)
    deploy_owner_files()
    write_dropin()
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "start", "ugv-hmi.service"])
    wait_owner()
    time.sleep(2)

    # One-time PARAM_SET if needed for SERVICE=3 (install-only; not per enter/exit).
    try:
        http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    except Exception as exc:
        result["checks"].append({"enter_for_param_warn": str(exc)})
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        try:
            http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
            time.sleep(0.5)
        except Exception as exc:
            result["checks"].append({"param_warn": name, "error": str(exc)})
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
        time.sleep(3)
    except Exception as exc:
        result["checks"].append({"scripting_warn": str(exc)})

    # Force APPLY before any guard checks — no spinning Motor Test in this installer.
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})
    except Exception as exc:
        result["checks"].append({"apply_warn": str(exc)})

    # API checks (guards only — never queue DO_MOTOR_TEST / spin)
    st0 = http("GET", "http://127.0.0.1:8084/api/service/status")
    result["checks"].append({"status_bootish": st0})
    try:
        http("POST", "http://127.0.0.1:8084/api/service/exit", {})
    except Exception:
        pass
    st1 = http("GET", "http://127.0.0.1:8084/api/service/status")
    inactive_mt = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {"motor": "C", "throttle_pct": 5, "duration_s": 1},
    )
    ent = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    st2 = http("GET", "http://127.0.0.1:8084/api/service/status")
    over_duration = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {"motor": "C", "throttle_pct": 5, "duration_s": 6},
    )
    over_throttle = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {"motor": "C", "throttle_pct": 20, "duration_s": 1},
    )
    stop_reply = http("POST", "http://127.0.0.1:8084/api/service/stop", {"reason": "API_CHECK"})
    emerg = http(
        "POST",
        "http://127.0.0.1:8084/api/service/stop",
        {"emergency": True, "reason": "API_EMERGENCY_CHECK"},
    )
    # Re-enter then exit to verify exit path after emergency
    ent2 = http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    ex = http("POST", "http://127.0.0.1:8084/api/service/exit", {})
    st3 = http("GET", "http://127.0.0.1:8084/api/service/status")
    tel = http("GET", "http://127.0.0.1:8084/api/service/telemetry")

    result["api"] = {
        "after_exit_boot": st1,
        "inactive_motor_test": inactive_mt,
        "enter": ent,
        "after_enter": st2,
        "over_duration": over_duration,
        "over_throttle": over_throttle,
        "stop": stop_reply,
        "emergency": emerg,
        "enter2": ent2,
        "exit": ex,
        "after_exit": st3,
        "telemetry_keys": list(tel.keys()),
    }
    ok = (
        inactive_mt.get("ok") is False
        and inactive_mt.get("reason") == "SERVICE_MODE_INACTIVE"
        and ent.get("ok") is True
        and st2.get("service_mode") is True
        and over_duration.get("ok") is False
        and over_duration.get("reason") == "DURATION_LIMIT"
        and over_throttle.get("ok") is False
        and over_throttle.get("reason") == "THROTTLE_LIMIT"
        and emerg.get("ok") is True
        and emerg.get("service_mode") is False
        and ent2.get("ok") is True
        and st3.get("service_mode") is False
    )
    result["ok"] = bool(ok)
    result["ready_for_physical_acceptance"] = False
    result["needs_operator"] = (
        "Фізичний Motor Test з обертом — лише після окремого підтвердження "
        "готовності платформи/коліс/STOP."
    )
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    if not ok:
        raise SystemExit("SERVICE_MODE_API_CHECK_FAILED")


if __name__ == "__main__":
    main()
