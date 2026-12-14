#!/usr/bin/env python3
"""Stop Owner briefly, FTP-get FC Lua, compare sha, restart Owner, restart scripting, watch HOLD_RX."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
ACTIVE = "/APM/scripts/ugv_brake.lua"
CAND = Path("/tmp/day43-service-mode/ugv_brake_service3.lua")
LOCAL = Path("/tmp/day43-fc-ugv_brake.lua")
RESULT = Path("/tmp/day43-probe-fc-lua-hold.json")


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


def texts(n=40):
    diag = http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")
    return [t.get("text") for t in (diag.get("statustext") or [])[-n:] if isinstance(t, dict) and t.get("text")]


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    result = {"motor_test_executed": False}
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

    connection = mavutil.mavlink_connection(PORT, baud=115200, source_system=255)
    try:
        connection.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(
            connection,
            target_system=connection.target_system,
            target_component=connection.target_component,
        )
        ftp.cmd_get([ACTIVE, str(LOCAL)])
        data = LOCAL.read_bytes()
        result["fc_sha256"] = hashlib.sha256(data).hexdigest()
        result["fc_bytes"] = len(data)
        result["has_UGVSRVMT01"] = b"UGVSRVMT01" in data
        result["has_WEB_MANUAL"] = b"WEB_MANUAL" in data
        result["has_UGVWEBMAN1"] = b"UGVWEBMAN1" in data
        if CAND.is_file():
            cand = CAND.read_bytes()
            result["candidate_sha256"] = hashlib.sha256(cand).hexdigest()
            result["matches_candidate"] = result["fc_sha256"] == result["candidate_sha256"]
        # Try read params via mavlink
        for name in ("UGVB_LINK", "UGVB_STEP", "UGVB_SERVICE", "UGVB_APPLY_ONLY", "UGVB_L_APPLY", "UGVB_L_RELEASE"):
            connection.mav.param_request_read_send(
                connection.target_system, connection.target_component, name.encode("ascii"), -1
            )
            msg = connection.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
            if msg is not None:
                result.setdefault("fc_params", {})[name] = float(msg.param_value)
    finally:
        connection.close()

    subprocess.check_call(["systemctl", "start", "ugv-hmi.service"])
    wait_owner()
    time.sleep(2)

    # Enter + scripting restart + watch texts
    http("POST", "http://127.0.0.1:8084/api/service/enter", {})
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        wait_done()
    http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    wait_done(15)
    time.sleep(2)
    http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"actor_id": 43})

    hold_rx = False
    seen = []
    deadline = time.time() + 45
    while time.time() < deadline:
        for t in texts(30):
            if t not in seen:
                seen.append(t)
            if t.startswith("UGVB_HOLD_RX WEB_MANUAL"):
                hold_rx = True
        interesting = [
            t
            for t in seen
            if any(
                k in t
                for k in (
                    "UGVB",
                    "Lua",
                    "Script",
                    "Invalid",
                    "Configure",
                    "Error",
                    "WEB_MANUAL",
                    "assert",
                )
            )
        ]
        print("hold_rx", hold_rx, "interesting", interesting[-5:], flush=True)
        if hold_rx:
            break
        time.sleep(0.5)

    result["hold_rx"] = hold_rx
    result["interesting_texts"] = [
        t
        for t in seen
        if any(
            k in t
            for k in (
                "UGVB",
                "Lua",
                "Script",
                "Invalid",
                "Configure",
                "Error",
                "WEB_MANUAL",
                "assert",
            )
        )
    ][-40:]
    # Leave service exited for safety if no hold_rx; Stage A will re-enter.
    if not hold_rx:
        try:
            http("POST", "http://127.0.0.1:8084/api/service/exit", {})
        except Exception:
            pass
    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
