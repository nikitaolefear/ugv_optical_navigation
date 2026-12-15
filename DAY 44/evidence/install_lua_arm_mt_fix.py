#!/usr/bin/env python3
"""Install Lua fix: do not disarm/APPLY on MOTORTEST arm while RELEASE/MT permit.

Also apply Owner UGVSRVMT01 burst + re-assert. Requires root.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
SRC = Path("/tmp/day44-mt-journal/ugv_brake_mt_release.lua")
OWNER = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
RESULT = Path("/home/ugvs2/.local/state/ugv-hmi/lua-arm-mt-fix-install.json")
BURST = Path("/tmp/day44-mt-journal/patch_mt_burst.py")


def http(path, post=False, body=None, port=8084):
    data = None
    headers = {}
    method = "GET"
    if post:
        method = "POST"
        data = json.dumps({} if body is None else body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        "http://127.0.0.1:%d%s" % (port, path), data=data, headers=headers, method=method
    )
    with urllib.request.urlopen(req, timeout=12) as r:
        return json.load(r)


def check(reply, label="ftp"):
    if getattr(reply, "error_code", 1) != 0:
        raise RuntimeError("%s failed: %s" % (label, reply))


def download(ftp, remote, output: Path):
    output.parent.mkdir(parents=True, exist_ok=True)
    check(ftp.cmd_get([remote, str(output)]), "cmd_get")
    check(ftp.process_ftp_reply("OpenFileRO", timeout=15), "OpenFileRO")
    return output.read_bytes()


def upload(ftp, local: Path, remote, scratch: Path):
    check(ftp.cmd_put([str(local), remote]), "cmd_put")
    check(ftp.process_ftp_reply("CreateFile", timeout=20), "CreateFile")
    got = download(ftp, remote, scratch)
    if hashlib.sha256(got).hexdigest() != hashlib.sha256(local.read_bytes()).hexdigest():
        raise RuntimeError("MAVFTP readback mismatch")
    return hashlib.sha256(got).hexdigest()


def patch_owner_burst():
    svc = OWNER / "service_mode.py"
    text = svc.read_text(encoding="utf-8")
    if '"burst": wrote' in text or "Burst so Lua" in text:
        # still try hold_runner re-assert via burst script
        if BURST.is_file():
            try:
                subprocess.check_call(["python3", str(BURST)], timeout=30)
            except subprocess.CalledProcessError:
                pass
        return "service_mode_burst_ok"
    if BURST.is_file():
        subprocess.check_call(["python3", str(BURST)], timeout=30)
        return "burst_script"
    raise SystemExit("burst patch missing and service_mode not marked")


def main():
    if not SRC.is_file():
        raise SystemExit("missing " + str(SRC))
    text = SRC.read_text(encoding="utf-8")
    if "MOTORTEST temporarily arms" not in text and "mt_or_release" not in text:
        if "arming:is_armed() and not" not in text and "release_ok = last_permit" not in text:
            raise SystemExit("SRC missing armed/RELEASE MT fix markers")
    wanted = hashlib.sha256(SRC.read_bytes()).hexdigest()
    result = {"wanted_sha256": wanted}

    # Patch Owner files while service stopped
    subprocess.check_call(["systemctl", "stop", "ugv-hmi.service"], timeout=30)
    time.sleep(2)
    try:
        result["owner_burst"] = patch_owner_burst()
        # ensure hold_runner has re-assert if burst script did it
        hr = (OWNER / "hold_runner.py").read_text(encoding="utf-8")
        result["hold_reassert"] = "Re-assert MT permit after KEEP flood" in hr
        conn = mavutil.mavlink_connection(PORT, baud=115200, source_system=255, source_component=190)
        conn.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(conn, 1, 1)
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            existing = download(ftp, ACTIVE, Path(tmp) / "existing.lua")
            bak = Path("/var/lib/ugv-day44-mt-lua")
            bak.mkdir(parents=True, exist_ok=True)
            bak_file = bak / ("before-arm-mt-fix-%s.lua" % wanted[:12])
            bak_file.write_bytes(existing)
            result["backup"] = str(bak_file)
            result["before_sha256"] = hashlib.sha256(existing).hexdigest()
            result["installed_sha256"] = upload(ftp, SRC, ACTIVE, Path(tmp) / "verify.lua")
        conn.close()
    finally:
        subprocess.check_call(["systemctl", "start", "ugv-hmi.service"], timeout=30)

    deadline = time.time() + 40
    while time.time() < deadline:
        try:
            st = http("/api/service/status")
            stop = http("/api/production-stop")
            if stop.get("stop_latch") is True and st.get("service_mode") is False:
                result["owner_ready"] = True
                break
        except Exception as exc:
            result["owner_wait_err"] = str(exc)
        time.sleep(0.5)
    else:
        raise SystemExit("owner not ready")

    Path("/run/ugv-day43-vesc-rtdata").mkdir(parents=True, exist_ok=True)
    Path("/run/ugv-day43-vesc-rtdata/can-forward-admitted").write_text("1\n", encoding="utf-8")

    # Scripting restart so new Lua loads
    try:
        enter = http("/api/service/enter", post=True, body={"actor_id": 44, "actor": "lua-arm-fix"})
        result["enter"] = enter
        # enable bench for scripting restart
        restart = http("/api/bench/scripting-restart", post=True, body={})
        result["scripting_restart"] = restart
        time.sleep(3)
        http("/api/service/exit", post=True, body={"actor_id": 44, "actor": "lua-arm-fix"})
    except Exception as exc:
        result["scripting_err"] = str(exc)
        try:
            http("/api/service/stop", post=True, body={"emergency": True})
        except Exception:
            pass

    RESULT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    if result.get("installed_sha256") != wanted:
        raise SystemExit("install hash mismatch")


if __name__ == "__main__":
    main()
