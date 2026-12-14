#!/usr/bin/env python3
"""Exclusive brief param/status read for UGVB_LINK and scripting texts. Stops Owner briefly."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from pymavlink import mavutil

PORT = "/dev/ttyACM1"


def main():
    subprocess.check_call(["systemctl", "stop", "ugv-hmi.service"])
    time.sleep(2)
    out = {}
    try:
        conn = mavutil.mavlink_connection(
            PORT, baud=115200, source_system=255, source_component=190, autoreconnect=False
        )
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            msg = conn.recv_match(type="HEARTBEAT", blocking=True, timeout=0.5)
            if msg and msg.get_srcSystem() == 1:
                out["hb"] = dict(custom_mode=msg.custom_mode, base_mode=msg.base_mode)
                break
        for name in (
            "UGVB_LINK",
            "UGVB_STEP",
            "UGVB_SERVICE",
            "UGVB_APPLY_ONLY",
            "UGVB_CH_APPLY",
            "UGVB_CH_RELEASE",
            "RC_OPTIONS",
        ):
            conn.mav.param_request_read_send(1, 1, name.encode(), -1)
            row = conn.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
            if row and str(row.param_id).rstrip("\x00") == name:
                out[name] = row.param_value
            else:
                # retry once
                conn.mav.param_request_read_send(1, 1, name.encode(), -1)
                row = conn.recv_match(type="PARAM_VALUE", blocking=True, timeout=2)
                out[name] = None if row is None else (str(row.param_id).rstrip("\x00"), row.param_value)
        texts = []
        end = time.monotonic() + 3
        while time.monotonic() < end:
            st = conn.recv_match(type="STATUSTEXT", blocking=True, timeout=0.3)
            if st:
                texts.append(st.text)
        out["statustext"] = texts[-15:]
        conn.close()
    finally:
        subprocess.check_call(["systemctl", "start", "ugv-hmi.service"])
        time.sleep(3)
    Path("/tmp/ugvb_link_read.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
