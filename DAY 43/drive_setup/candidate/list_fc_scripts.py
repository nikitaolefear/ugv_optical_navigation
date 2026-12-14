#!/usr/bin/env python3
"""List /APM/scripts on FC and verify ugv_brake.lua presence/sha."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from pymavlink import mavftp, mavutil

PORT = "/dev/ttyACM1"
RESULT = Path("/tmp/day43-fc-scripts.json")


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
    result = {}
    try:
        connection.wait_heartbeat(timeout=10)
        ftp = mavftp.MAVFTP(
            connection,
            target_system=connection.target_system,
            target_component=connection.target_component,
        )
        # list
        listing = []
        try:
            # cmd_list signature varies; try common forms
            ret = ftp.cmd_list(["/APM/scripts"])
            result["list_ret"] = repr(ret)[:500]
        except Exception as exc:
            result["list_error"] = repr(exc)
        local = Path("/tmp/day43-fc-ugv_brake-now.lua")
        try:
            ftp.cmd_get(["/APM/scripts/ugv_brake.lua", str(local)])
            data = local.read_bytes()
            result["ugv_brake"] = {
                "sha256": hashlib.sha256(data).hexdigest(),
                "bytes": len(data),
                "has_WEB": b"UGVWEBMAN1" in data,
                "has_MT": b"UGVSRVMT01" in data,
                "head": data[:180].decode("utf-8", errors="replace"),
            }
        except Exception as exc:
            result["get_error"] = repr(exc)
        # try other common script names
        for name in ("ugv_stage3.lua", "stage3.lua", "s3.lua", "corsource.lua"):
            p = Path(f"/tmp/day43-fc-{name}")
            try:
                ftp.cmd_get([f"/APM/scripts/{name}", str(p)])
                if p.is_file():
                    result.setdefault("other", {})[name] = {
                        "bytes": p.stat().st_size,
                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    }
            except Exception:
                pass
    finally:
        connection.close()
        subprocess.check_call(["systemctl", "start", "ugv-hmi.service"])

    RESULT.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
