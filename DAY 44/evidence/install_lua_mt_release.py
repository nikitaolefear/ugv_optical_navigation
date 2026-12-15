#!/usr/bin/env python3
"""Exclusive-serial MAVFTP install of RELEASE-safe MT Lua; no VESC changes."""
from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
SRC = Path("/tmp/ugv_brake_mt_release.lua")
BACKUP_DIR = Path("/var/lib/ugv-day44-mt-lua")
RESULT = Path("/var/lib/ugv-day44-extnav-svc/lua-mt-release-install.json")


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


def main():
    if not SRC.is_file():
        raise SystemExit("missing " + str(SRC))
    wanted = hashlib.sha256(SRC.read_bytes()).hexdigest()
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    result = {"wanted_sha256": wanted, "src": str(SRC)}

    subprocess.check_call(["systemctl", "stop", "ugv-hmi.service"], timeout=30)
    time.sleep(2)
    try:
        conn = mavutil.mavlink_connection(PORT, baud=115200, source_system=255, source_component=190)
        conn.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(conn, 1, 1)
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            existing = download(ftp, ACTIVE, Path(tmp) / "existing.lua")
            bak = BACKUP_DIR / ("pixhawk-before-mt-release-%s.lua" % wanted[:12])
            bak.write_bytes(existing)
            result["backup"] = str(bak)
            result["before_sha256"] = hashlib.sha256(existing).hexdigest()
            result["installed_sha256"] = upload(ftp, SRC, ACTIVE, Path(tmp) / "verify.lua")
        conn.close()
    finally:
        subprocess.check_call(["systemctl", "start", "ugv-hmi.service"], timeout=30)

    # wait owner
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

    # restore can-forward marker
    Path("/run/ugv-day43-vesc-rtdata").mkdir(parents=True, exist_ok=True)
    Path("/run/ugv-day43-vesc-rtdata/can-forward-admitted").write_text("1\n", encoding="utf-8")

    # scripting restart under SERVICE
    entered = http("/api/service/enter", post=True)
    result["enter"] = entered
    restarted = http("/api/bench/scripting-restart", post=True, body={})
    result["scripting_restart"] = restarted
    time.sleep(8)
    # exit protected
    result["exit"] = http("/api/service/exit", post=True)
    RESULT.write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, default=str))
    if result.get("installed_sha256") != wanted:
        raise SystemExit("hash mismatch")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
