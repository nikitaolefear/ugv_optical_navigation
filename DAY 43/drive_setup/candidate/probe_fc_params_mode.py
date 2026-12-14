#!/usr/bin/env python3
"""Stop Owner, read FC UGVB_* + mode/arming + scripting texts via sole serial."""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

from pymavlink import mavutil

PORT = "/dev/ttyACM1"
RESULT = Path("/tmp/day43-fc-params-mode.json")


def main():
    if os.geteuid() != 0:
        raise SystemExit("need root")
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
    result = {"params": {}, "statustext": [], "heartbeat": None}
    try:
        connection.wait_heartbeat(timeout=10)
        hb = connection.recv_match(type="HEARTBEAT", blocking=True, timeout=3)
        if hb is not None:
            result["heartbeat"] = {
                "custom_mode": int(hb.custom_mode),
                "base_mode": int(hb.base_mode),
                "armed": bool(hb.base_mode & 128),
                "system_status": int(hb.system_status),
            }
        names = [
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
            "SCR_HEAP_SIZE",
            "SCR_VM_I_COUNT",
            "SERVO5_FUNCTION",
            "SERVO6_FUNCTION",
            "RC_OPTIONS",
        ]
        for name in names:
            connection.mav.param_request_read_send(
                connection.target_system,
                connection.target_component,
                name.encode("ascii"),
                -1,
            )
            msg = connection.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
            if msg is None:
                result["params"][name] = None
            else:
                pid = msg.param_id
                if isinstance(pid, bytes):
                    pid = pid.decode("ascii", errors="ignore")
                pid = pid.rstrip("\x00")
                result["params"][name] = {"id": pid, "value": float(msg.param_value)}

        # Collect STATUSTEXT for a few seconds (scripting errors)
        deadline = time.time() + 8
        while time.time() < deadline:
            msg = connection.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
            if msg is None:
                continue
            text = msg.text
            if isinstance(text, bytes):
                text = text.decode("utf-8", errors="replace")
            result["statustext"].append({"severity": int(msg.severity), "text": text})

        # Trigger scripting restart via COMMAND_LONG and watch errors
        connection.mav.command_long_send(
            connection.target_system,
            connection.target_component,
            42701,  # MAV_CMD_SCRIPTING
            0,
            3,  # stop+restart
            0,
            0,
            0,
            0,
            0,
            0,
        )
        deadline = time.time() + 12
        while time.time() < deadline:
            msg = connection.recv_match(type="STATUSTEXT", blocking=True, timeout=1)
            if msg is None:
                continue
            text = msg.text
            if isinstance(text, bytes):
                text = text.decode("utf-8", errors="replace")
            result["statustext"].append({"severity": int(msg.severity), "text": text})
    finally:
        connection.close()
        subprocess.check_call(["systemctl", "start", "ugv-hmi.service"])

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
