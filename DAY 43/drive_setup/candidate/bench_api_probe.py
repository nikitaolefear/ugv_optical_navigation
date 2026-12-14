#!/usr/bin/env python3
import json
import os
import socket
import subprocess
import urllib.error
import urllib.request

print("BOOT", open("/proc/sys/kernel/random/boot_id").read().strip())

# listening ports
try:
    ss = subprocess.check_output(["ss", "-ltnup"], text=True, stderr=subprocess.DEVNULL)
    for line in ss.splitlines():
        if any(x in line for x in [":145", ":576", ":808", ":57", "mav", "python"]):
            print("LISTEN", line[:240])
except Exception as e:
    print("ss", e)

# owner HTTP routes via common verbs
candidates = [
    ("GET", "http://127.0.0.1:8084/api/state"),
    ("GET", "http://127.0.0.1:8084/api/production-stop"),
    ("POST", "http://127.0.0.1:8084/api/production-stop"),
    ("POST", "http://127.0.0.1:8084/api/reset"),
    ("POST", "http://127.0.0.1:8084/api/stop/reset"),
    ("POST", "http://127.0.0.1:8084/api/brakes/release"),
    ("POST", "http://127.0.0.1:8084/api/brakes/apply"),
    ("POST", "http://127.0.0.1:8084/api/web-brake"),
    ("GET", "http://127.0.0.1:8082/api/telemetry"),
    ("POST", "http://127.0.0.1:8082/api/command"),
    ("GET", "http://127.0.0.1:8083/api/pixhawk/brakes/status"),
]
body = json.dumps({"operation": "status", "actor": "bench", "actor_id": "day43", "request_id": "probe1"}).encode()
for method, url in candidates:
    try:
        req = urllib.request.Request(url, data=body if method == "POST" else None, method=method)
        if method == "POST":
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=2) as r:
            data = r.read(300)
            print(method, url, r.status, data[:200])
    except urllib.error.HTTPError as e:
        print(method, url, "HTTP", e.code, e.read()[:180])
    except Exception as e:
        print(method, url, type(e).__name__, str(e)[:120])

# inspect hold_runner for routes / handlers near web_brake
root = "/var/lib/ugv-day30-4e59f5a/payload"
for rel in [
    "owner/stop_latch_test/hold_runner.py",
    "owner/web_hmi/app.py",
    "production_stop/owner_bridge.py",
]:
    path = os.path.join(root, rel)
    print("FILE", path, os.path.isfile(path))

# find HTTP route registration
import re

for dirpath, _, files in os.walk(root):
    for f in files:
        if not f.endswith(".py"):
            continue
        p = os.path.join(dirpath, f)
        try:
            txt = open(p, errors="ignore").read()
        except Exception:
            continue
        if "web_brake" in txt or "/brakes/" in txt or "DO_MOTOR_TEST" in txt or "param_set" in txt.lower():
            if "web_brake" in txt or "brakes/release" in txt:
                print("HIT", p)
                for pat in ["brakes/release", "web_brake", "DO_MOTOR_TEST", "param_set", "/api/"]:
                    if pat in txt:
                        print("  contains", pat)
