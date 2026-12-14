#!/usr/bin/env python3
import json
import re
import urllib.error
import urllib.request

ROOT = "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py"
txt = open(ROOT, errors="ignore").read()
for pat in [
    r"add_route\([^\)]+\)",
    r"@.*route[^\n]+",
    r"/api/[a-zA-Z0-9_\-/]+",
    r"web_brake\(",
    r"DO_MOTOR",
    r"command_long",
    r"param_set",
]:
    hits = re.findall(pat, txt)
    if hits:
        print("PAT", pat, "count", len(hits))
        for h in hits[:30]:
            print(" ", h[:200])

# Also scan web_hmi app and pixhawk routes in auth package
import os

for base in [
    "/var/lib/ugv-day30-4e59f5a/payload",
    "/opt/ugv-disarm/package",
]:
    for dirpath, _, files in os.walk(base):
        for f in files:
            if f.endswith(".py") and ("route" in f or "app" in f or "wsgi" in f or "api" in f or "bridge" in f):
                p = os.path.join(dirpath, f)
                try:
                    t = open(p, errors="ignore").read()
                except Exception:
                    continue
                if "/api/pixhawk/brakes" in t or "/api/command" in t or "motor_test" in t.lower():
                    print("FILE", p)
                    for line in t.splitlines():
                        if any(
                            x in line
                            for x in (
                                "/api/pixhawk/brakes",
                                "/api/command",
                                "motor_test",
                                "DO_MOTOR",
                                "param_set",
                                "web_brake",
                            )
                        ):
                            print(" ", line.strip()[:220])


def req(method, url, data=None, headers=None):
    body = None if data is None else json.dumps(data).encode()
    r = urllib.request.Request(url, data=body, method=method)
    r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=3) as resp:
            return resp.status, resp.read()[:500]
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:500]
    except Exception as e:
        return type(e).__name__, str(e)[:200]


# Trusted host for auth HMI
for host in ["localhost", "ugvs2.local", "127.0.0.1", "10.0.0.3"]:
    code, body = req(
        "GET",
        "http://127.0.0.1:8083/api/pixhawk/brakes/status",
        headers={"Host": host},
    )
    print("HOST", host, code, body[:160])

# Probe 8082 command shapes
shapes = [
    {},
    {"action": "status"},
    {"command": "status"},
    {"op": "status"},
    {"type": "brake", "operation": "status"},
]
for data in shapes:
    code, body = req("POST", "http://127.0.0.1:8082/api/command", data)
    print("CMD8082", data, code, body[:200])
