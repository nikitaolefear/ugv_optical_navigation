#!/usr/bin/env python3
"""APPLY+stop KEEP, reinstall fixed SERVICE=3 Lua, service RELEASE, hold KEEP."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import time
import urllib.request
import uuid
from pathlib import Path

KEEP_PID = Path("/tmp/day43-keep-lease.pid")


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode() or "{}")


def main():
    # stop KEEP
    if KEEP_PID.exists():
        try:
            os.kill(int(KEEP_PID.read_text().strip()), signal.SIGTERM)
        except Exception:
            pass
        KEEP_PID.unlink(missing_ok=True)
    subprocess.call(["pkill", "-f", "day43-keep-lease.py"])
    time.sleep(0.3)
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
    except Exception as e:
        print("apply_err", e)
    # force apply-only params while Owner still up if bench enabled
    for name, value in (("UGVB_APPLY_ONLY", 1.0), ("UGVB_SERVICE", 0.0)):
        try:
            http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
            time.sleep(0.5)
        except Exception as e:
            print("param_err", name, e)
    try:
        http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
        time.sleep(2)
    except Exception as e:
        print("restart_err", e)
    print("PREP_DONE", flush=True)


if __name__ == "__main__":
    main()
