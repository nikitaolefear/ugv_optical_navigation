#!/usr/bin/env python3
import json
import subprocess
import urllib.request


def get(url):
    return json.load(urllib.request.urlopen(url, timeout=5))


prod = get("http://127.0.0.1:8084/api/production-stop")
diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
tel = get("http://127.0.0.1:8082/api/telemetry")
pwm = diag.get("brake_pwm") or {}
vr = tel.get("vesc_rtdata") or {}
print("brake_release", prod.get("brake_release"))
print("stop_latch", prod.get("stop_latch"))
print("movement_allowed", prod.get("movement_allowed"))
print("web", json.dumps(prod.get("web_brake"), ensure_ascii=False))
print(
    "pwm",
    {
        k: pwm.get(k)
        for k in ("servo5_raw_us", "servo6_raw_us", "brake_command")
    },
)
print("armed", tel.get("armed"))
print("sole", vr.get("sole_serial_owner"))
print(
    "left",
    {
        k: (vr.get("left") or {}).get(k)
        for k in ("state", "vesc_id", "rpm", "duty", "fault_code", "voltage_v", "age_s")
    },
)
print(
    "right",
    {
        k: (vr.get("right") or {}).get(k)
        for k in ("state", "vesc_id", "rpm", "duty", "fault_code", "voltage_v", "age_s")
    },
)
print("bench", get("http://127.0.0.1:8084/api/bench/motor-test/status"))
print(
    "cmdline",
    subprocess.check_output(["pgrep", "-af", "stop_latch_test.hold_runner"], text=True).strip(),
)
import os

print(
    "dropin",
    os.path.exists("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf"),
)
params = diag.get("parameters") or {}
print("UGVB", {k: params.get(k) for k in ("UGVB_SERVICE", "UGVB_APPLY_ONLY")})
