#!/usr/bin/env python3
"""One-time live deliver of SERVICE MODE Owner+Lua with backup/rollback.

Does NOT run spinning Motor Test. Verifies API enter/exit/stop priority only.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import tempfile
import shutil
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = Path("/dev/ttyACM1")
ACTIVE = "/APM/scripts/ugv_brake.lua"
CANDIDATE_LUA = Path("/var/lib/ugv-day43-service-mode/staging/ugv_brake_service3.lua")
BACKUP_DIR = Path("/var/lib/ugv-day43-service-mode") / ("upgrade-" + uuid.uuid4().hex)
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
PAYLOAD_STOP = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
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
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 1:
                raise
            return
        time.sleep(0.5)
    raise RuntimeError("serial still busy")


def _ftp_check(reply, label="ftp"):
    if getattr(reply, "error_code", 1) != 0:
        raise RuntimeError(f"{label} failed: {reply}")


def wait_fc(connection, kind, matches, seconds=5):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        row = connection.recv_match(type=kind, blocking=True, timeout=0.25)
        if row is not None and (row.get_srcSystem(), row.get_srcComponent()) == (1, 1) and matches(row):
            return row
    raise RuntimeError(f"No qualifying {kind} from Pixhawk")


def verify_hold(connection):
    row = wait_fc(connection, "HEARTBEAT", lambda hb: hb.autopilot == 3 and hb.type == 10)
    if row.custom_mode != 4 or row.base_mode & 128 or not Path("/run/ugv-disarm-policy/inhibit").is_file():
        raise RuntimeError("Fresh HOLD/DISARMED and trusted inhibit required")


def activate_lua(connection):
    verify_hold(connection)
    mav = mavutil.mavlink
    connection.mav.command_long_send(1, 1, mav.MAV_CMD_SCRIPTING, 0, 3, 0, 0, 0, 0, 0, 0)
    ack = wait_fc(connection, "COMMAND_ACK", lambda row: row.command == mav.MAV_CMD_SCRIPTING)
    if ack.result != mav.MAV_RESULT_ACCEPTED:
        raise RuntimeError(f"Lua restart rejected: {ack.result}")
    verify_hold(connection)
    connection.mav.command_long_send(
        1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0, mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW, 0, 0, 0, 0, 0, 0
    )
    pwm = wait_fc(connection, "SERVO_OUTPUT_RAW", lambda row: row.port == 0)
    if (pwm.servo5_raw, pwm.servo6_raw) != (999, 999):
        raise RuntimeError("Fresh FC APPLY 999/999 required after Lua restart")


def install_lua(path: Path):
    """MAVFTP put MUST call process_ftp_reply or the remote file is never created."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    connection = mavutil.mavlink_connection(
        str(PORT), baud=115200, source_system=255, source_component=190, autoreconnect=False
    )
    try:
        heartbeat = connection.wait_heartbeat(timeout=10)
        if (heartbeat is None or (heartbeat.get_srcSystem(), heartbeat.get_srcComponent()) != (1, 1)
                or heartbeat.custom_mode != 4 or heartbeat.base_mode & 128):
            raise RuntimeError("Fresh FC HOLD/DISARMED required")
        ftp = mavftp.MAVFTP(connection, 1, 1)
        local_bak = BACKUP_DIR / "pixhawk-before-service-mode.lua"
        _ftp_check(ftp.cmd_get([ACTIVE, str(local_bak)]), "backup_get")
        _ftp_check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "backup_open")
        if not local_bak.is_file() or local_bak.stat().st_size == 0:
            raise RuntimeError("Missing or empty Pixhawk backup")
        autoload = verify_autoload(ftp)
        (BACKUP_DIR / "autoload.json").write_text(json.dumps(autoload), encoding="ascii")
        (BACKUP_DIR / "swap-pending").touch()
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
        if verify_autoload(ftp) != json.loads((BACKUP_DIR / "autoload.json").read_text(encoding="ascii")):
            raise RuntimeError("Lua autoload inventory changed")
        activate_lua(connection)
        (BACKUP_DIR / "install-meta.json").write_text(
            json.dumps(meta, indent=2), encoding="utf-8"
        )
        return meta
    finally:
        connection.close()


OWNER_FILES = {
    "service_mode.py": "service_mode.py",
    "bench_motor_test.py": "bench_motor_test.py",
    "motor_test_journal.py": "motor_test_journal.py",
    "live_hold_runner.py": "hold_runner.py",
    "live_server.py": "server.py",
}


OBSERVER = "stage3_src_observer.lua"
OBSERVER_SHA256 = "960f125c87258957cf07c2c13c5c83c4395f478fa0758fbffbd0263b98e49499"


def verify_autoload(ftp):
    _ftp_check(ftp.cmd_list(["/APM/scripts"]), "list_scripts")
    names = sorted(entry.name for entry in ftp.list_result
                   if not entry.is_dir and entry.name.lower().endswith(".lua"))
    if names not in (["ugv_brake.lua"], [OBSERVER, "ugv_brake.lua"]):
        raise RuntimeError(f"Unexpected Lua autoload inventory: {names}")
    if OBSERVER in names:
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory) / OBSERVER
            _ftp_check(ftp.cmd_get([f"/APM/scripts/{OBSERVER}", str(local)]), "observer_get")
            _ftp_check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "observer_open")
            data = local.read_bytes()
            if len(data) != 341 or hashlib.sha256(data).hexdigest() != OBSERVER_SHA256:
                raise RuntimeError("Stage 3 observer differs from attested DAY27 bytes")
    return names


def backup_owner():
    DROPIN.stat()
    for src in OWNER_FILES:
        if not (CANDIDATE_LUA.parent / src).is_file():
            raise RuntimeError(f"Missing Owner candidate: {src}")
    BACKUP_DIR.mkdir(mode=0o700, exist_ok=False)
    shutil.copy2(DROPIN, BACKUP_DIR / "owner.dropin")
    (BACKUP_DIR / "boot-id").write_text(BOOT, encoding="ascii")
    for dst in OWNER_FILES.values():
        source = PAYLOAD_STOP / dst
        if source.exists():
            shutil.copy2(source, BACKUP_DIR / dst)
        elif dst == "motor_test_journal.py":
            (BACKUP_DIR / "journal-was-absent").touch()
        else:
            raise RuntimeError(f"Missing installed Owner source: {dst}")


def deploy_owner_files():
    for src, dst in OWNER_FILES.items():
        shutil.copy2(CANDIDATE_LUA.parent / src, PAYLOAD_STOP / dst)


def hold_only_dropin(text):
    old = f"--functional-brake-boot-id {BOOT}"
    automatic = "--functional-brake-boot-id current-hold-only"
    if text.count(old) + text.count(automatic) != 1 or "--brake-hold-only" not in text:
        raise RuntimeError("Unexpected Owner drop-in")
    lines = text.splitlines(keepends=True)
    filtered = [line for line in lines if line.strip().split()[:2]
                != ["--isolated-brake-cycle", "VESC_ISOLATED_WEB_MANUAL"]]
    protected = "".join(filtered).replace(old, automatic)
    if "--isolated-brake-cycle" in protected:
        raise RuntimeError("Unexpected isolated brake profile")
    return protected


def set_hold_only_dropin():
    contents = hold_only_dropin(DROPIN.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(dir=DROPIN.parent) as directory:
        staged = Path(directory) / DROPIN.name
        shutil.copy2(DROPIN, staged)
        staged.write_text(contents, encoding="utf-8")
        os.replace(staged, DROPIN)
    run(["systemctl", "daemon-reload"])


def restore_owner_files():
    shutil.copy2(BACKUP_DIR / "owner.dropin", DROPIN)
    for dst in OWNER_FILES.values():
        if dst == "motor_test_journal.py" and (BACKUP_DIR / "journal-was-absent").is_file():
            (PAYLOAD_STOP / dst).unlink(missing_ok=True)
        else:
            shutil.copy2(BACKUP_DIR / dst, PAYLOAD_STOP / dst)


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


def restore_lua():
    saved = BACKUP_DIR / "pixhawk-before-service-mode.lua"
    if not saved.is_file() or saved.stat().st_size == 0:
        raise RuntimeError("Missing rollback Lua")
    connection = mavutil.mavlink_connection(
        str(PORT), baud=115200, source_system=255, source_component=190, autoreconnect=False
    )
    try:
        verify_hold(connection)
        ftp = mavftp.MAVFTP(connection, 1, 1)
        _ftp_check(ftp.cmd_put([str(saved), ACTIVE]), "rollback_put")
        _ftp_check(ftp.process_ftp_reply("CreateFile", timeout=20), "rollback_create")
        check = BACKUP_DIR / "rollback-readback.lua"
        _ftp_check(ftp.cmd_get([ACTIVE, str(check)]), "rollback_get")
        _ftp_check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "rollback_open")
        if saved.read_bytes() != check.read_bytes():
            raise RuntimeError("Rollback readback mismatch")
        if verify_autoload(ftp) != json.loads((BACKUP_DIR / "autoload.json").read_text(encoding="ascii")):
            raise RuntimeError("Lua autoload inventory changed")
        activate_lua(connection)
    finally:
        connection.close()


def protected_state():
    status = http("GET", "http://127.0.0.1:8084/api/service/status")
    tel = http("GET", "http://127.0.0.1:8084/api/service/telemetry")
    stop = http("GET", "http://127.0.0.1:8084/api/production-stop")
    mode = http("GET", "http://127.0.0.1:8082/api/telemetry").get("flight_mode") or {}
    owner = subprocess.check_output(
        ["systemctl", "show", "ugv-hmi.service", "-p", "MainPID", "--value"], text=True
    ).strip()
    holders = subprocess.check_output(["fuser", str(PORT)], stderr=subprocess.DEVNULL, text=True).split()
    armed = tel.get("armed") or {}
    pwm = tel.get("brake_pwm") or {}
    if (owner == "0" or holders != [owner] or mode.get("state") != "FRESH"
            or (mode.get("value") or {}).get("custom_mode") != 4
            or status.get("service_mode") is not False
            or status.get("motor_test_active") is not False
            or status.get("suppress_cutoff_tx") is not False
            or stop.get("stop_latch") is not True
            or stop.get("movement_allowed") is not False
            or not Path("/run/ugv-disarm-policy/inhibit").is_file()
            or armed.get("state") != "FRESH" or armed.get("value") != "DISARMED"
            or pwm.get("servo_state") != "FRESH"
            or (pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")) != (999, 999)):
        raise RuntimeError("Protected Owner state unconfirmed")


def restore_attempt(path):
    global BACKUP_DIR
    root = CANDIDATE_LUA.parent.parent
    path = path.resolve(strict=True)
    if (path.parent != root or not path.name.startswith("upgrade-")
            or path.stat().st_uid != 0 or path.stat().st_mode & 0o077
            or (path / "boot-id").read_text(encoding="ascii") != BOOT
            or not (path / "swap-pending").is_file()
            or not Path("/run/ugv-disarm-policy/inhibit").is_file()):
        raise RuntimeError("Invalid rollback evidence or current boot")
    BACKUP_DIR = path
    stop_owner()
    restore_lua()
    restore_owner_files()
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "start", "ugv-hmi.service"])
    wait_owner()
    protected_state()
    print("Rollback files and protected Owner state verified")


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    parser = argparse.ArgumentParser()
    parser.add_argument("--confirm-independent-traction-block", action="store_true",
                        help="Attest separately confirmed independent hardware traction block")
    parser.add_argument("--restore", type=Path, help="Restore an explicitly selected same-boot backup")
    args = parser.parse_args()
    if not args.confirm_independent_traction_block:
        raise RuntimeError("Independent hardware traction block and operator admission required")
    if args.restore is not None:
        restore_attempt(args.restore)
        return
    if not CANDIDATE_LUA.is_file():
        raise SystemExit(f"missing {CANDIDATE_LUA}")
    hold_only_dropin(DROPIN.read_text(encoding="utf-8"))
    protected_state()
    backup_owner()
    print(f"Recovery evidence: {BACKUP_DIR}", flush=True)
    stop_owner()
    try:
        result = install_lua(CANDIDATE_LUA)
        deploy_owner_files()
        set_hold_only_dropin()
        run(["systemctl", "start", "ugv-hmi.service"])
        wait_owner()
        protected_state()
    except Exception:
        if (BACKUP_DIR / "swap-pending").is_file():
            stop_owner()
            restore_lua()
            restore_owner_files()
            run(["systemctl", "daemon-reload"])
        run(["systemctl", "start", "ugv-hmi.service"])
        wait_owner()
        protected_state()
        raise
    # The running FC script has not yet been independently attested.
    print(json.dumps({"lua_file": result, "restart_ack": "ACCEPTED", "runtime_attestation": "PENDING", "backup": str(BACKUP_DIR)}))


if __name__ == "__main__":
    if os.geteuid() != 0:
        raise SystemExit("need root")
    with open("/run/lock/ugv-day44-service-mode.lock", "a", encoding="ascii") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main()
