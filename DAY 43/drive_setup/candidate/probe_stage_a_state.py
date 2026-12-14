#!/usr/bin/env python3
import json
import urllib.request


def get(url):
    with urllib.request.urlopen(url, timeout=8) as r:
        return json.loads(r.read().decode() or "{}")


svc = get("http://127.0.0.1:8084/api/service/status")
prod = get("http://127.0.0.1:8084/api/production-stop")
diag = get("http://127.0.0.1:8084/api/owner-diagnostics")
pwm = diag.get("brake_pwm") or {}
print(
    json.dumps(
        {
            "service_mode": svc.get("service_mode"),
            "motor_test_active": svc.get("motor_test_active"),
            "stop_latch": prod.get("stop_latch"),
            "phase": prod.get("brake_release"),
            "pwm": {
                "s5": pwm.get("servo5_raw_us"),
                "s6": pwm.get("servo6_raw_us"),
                "cmd": pwm.get("brake_command"),
            },
        },
        ensure_ascii=False,
    )
)
