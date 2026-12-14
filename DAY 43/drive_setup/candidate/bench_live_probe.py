#!/usr/bin/env python3
"""Read-only probe for DAY43 bench Motor Test readiness. No RELEASE/Motor Test."""
import json
import os
import urllib.request

print("BOOT", open("/proc/sys/kernel/random/boot_id").read().strip())
roots = [
    "/opt/ugv-disarm/package/owner",
    "/var/lib/ugv-day30-4e59f5a/payload/owner",
    "/opt/ugv-tilted-observe/20261117/package/owner",
    "/opt/ugv-externalnav-recovery/20261117/package/owner",
]
for root in roots:
    hr = os.path.join(root, "stop_latch_test/hold_runner.py")
    wm = os.path.join(root, "production_stop/web_manual_link.py")
    print("ROOT", root)
    print("  hold", os.path.isfile(hr), "web_manual", os.path.isfile(wm))
    txt = open(hr, errors="ignore").read() if os.path.isfile(hr) else ""
    print("  WEB_MANUAL", "VESC_ISOLATED_WEB_MANUAL" in txt)
    print("  isolated_arg", "--isolated-brake-cycle" in txt)

# live cmdline
import subprocess

out = subprocess.check_output(["pgrep", "-af", "stop_latch_test.hold_runner"], text=True)
for line in out.splitlines():
    if "hold_runner" in line and "bash" not in line:
        print("OWNER", line[:500])

for port_path in [
    "http://127.0.0.1:8084/api/production-stop",
    "http://127.0.0.1:8084/api/state",
    "http://127.0.0.1:8082/api/telemetry",
]:
    try:
        d = json.load(urllib.request.urlopen(port_path, timeout=3))
        print("OK", port_path)
        if "production-stop" in port_path:
            print(
                json.dumps(
                    {
                        "stop_latch": d.get("stop_latch"),
                        "reset_available": d.get("reset_available"),
                        "brake_release": d.get("brake_release"),
                        "web_brake": d.get("web_brake"),
                        "traction_readiness": d.get("traction_readiness"),
                        "blocking_reasons": d.get("blocking_reasons"),
                    },
                    ensure_ascii=False,
                )
            )
        elif "state" in port_path:
            print(
                {
                    k: d.get(k)
                    for k in (
                        "pixhawk_mode",
                        "pixhawk_disarmed",
                        "reset_allowed",
                        "stop_latch",
                        "movement_allowed",
                    )
                }
            )
        else:
            vr = d.get("vesc_rtdata") or {}
            print("sole", vr.get("sole_serial_owner"))
            for side in ("left", "right"):
                x = vr.get(side) or {}
                print(
                    side,
                    {
                        k: x.get(k)
                        for k in (
                            "vesc_id",
                            "voltage_v",
                            "rpm",
                            "duty",
                            "fault_code",
                            "motor_current_a",
                            "state",
                        )
                    },
                )
    except Exception as e:
        print("ERR", port_path, e)

# HMI brake endpoints
for path in [
    "/api/pixhawk/brakes/status",
    "/api/pixhawk/brakes/release",
    "/api/pixhawk/brakes/apply",
    "/api/pixhawk/brakes/reset",
]:
    try:
        req = urllib.request.Request("http://127.0.0.1:8083" + path, method="GET")
        with urllib.request.urlopen(req, timeout=2) as r:
            print("HMI", path, r.status, r.read()[:200])
    except Exception as e:
        print("HMI", path, type(e).__name__, str(e)[:120])
