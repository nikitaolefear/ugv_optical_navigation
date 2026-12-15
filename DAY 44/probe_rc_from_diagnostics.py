#!/usr/bin/env python3
import json
import urllib.request


def http(path, port=8084):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
        return json.load(resp)


for path in ("/api/owner-diagnostics", "/api/telemetry"):
    port = 8084 if "owner" in path or path.startswith("/api/owner") else 8082
    if path == "/api/telemetry":
        port = 8082
    try:
        data = http(path, port=port)
    except Exception as exc:  # noqa: BLE001
        print(path, "ERR", exc)
        continue
    print("PATH", path, "port", port)
    print("KEYS", sorted(data)[:80])
    for key, value in data.items():
        lk = str(key).lower()
        if any(token in lk for token in ("rc", "radio", "rssi", "failsafe", "heartbeat", "message")):
            print("FIELD", key, json.dumps(value, default=str)[:500])
