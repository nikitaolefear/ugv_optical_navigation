#!/usr/bin/env python3
"""Deploy DAY43 bench patches, enable service Owner, run RELEASE+MotorTest C/D."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
PAYLOAD_STOP = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")
NGINX = Path("/etc/nginx/conf.d/ugv-hmi.conf")
TMP = Path("/tmp/day43-bench-deploy")


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def http(method, url, data=None, timeout=5):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw.decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            parsed = json.loads(raw.decode() or "{}")
        except Exception:
            parsed = {"raw": raw.decode(errors="replace")[:500]}
        return e.code, parsed


def telemetry():
    _, d = http("GET", "http://127.0.0.1:8082/api/telemetry")
    vr = d.get("vesc_rtdata") or {}
    out = {}
    for side in ("left", "right"):
        x = vr.get(side) or {}
        out[side] = {
            k: x.get(k)
            for k in (
                "state",
                "vesc_id",
                "rpm",
                "duty",
                "voltage_v",
                "motor_current_a",
                "battery_current_a",
                "fault_code",
                "age_s",
            )
        }
    out["sole"] = vr.get("sole_serial_owner")
    out["armed"] = d.get("armed")
    out["flight_mode"] = d.get("flight_mode")
    return out


def production():
    _, d = http("GET", "http://127.0.0.1:8084/api/production-stop")
    return d


def wait_owner(timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            code, d = http("GET", "http://127.0.0.1:8084/api/production-stop")
            if code == 200 and isinstance(d, dict):
                return d
        except Exception:
            pass
        time.sleep(0.5)
    raise SystemExit("OWNER_NOT_READY")


def deploy():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    # backup once
    bak = Path("/var/lib/ugv-day43-bench-backup")
    bak.mkdir(parents=True, exist_ok=True)
    for name in ("hold_runner.py", "server.py"):
        src = PAYLOAD_STOP / name
        dst = bak / name
        if not dst.exists():
            shutil.copy2(src, dst)
    shutil.copy2(TMP / "bench_motor_test.py", PAYLOAD_STOP / "bench_motor_test.py")
    shutil.copy2(TMP / "live_hold_runner.py", PAYLOAD_STOP / "hold_runner.py")
    shutil.copy2(TMP / "live_server.py", PAYLOAD_STOP / "server.py")
    shutil.copy2(TMP / "live_ugv-hmi.conf", NGINX)
    dropin = f"""# DAY43 bench service Owner
[Service]
ExecStart=
ExecStart=/opt/ugv-disarm/venv-owner/bin/python -u -m stop_latch_test.hold_runner \\
  --journal /home/ugvs2/.local/state/ugv-hmi/hold-bench.jsonl \\
  --web-disarm-socket /run/ugv-pixhawk-control/backend.sock \\
  --web-disarm-db /var/lib/ugv-pixhawk/disarm.sqlite3 \\
  --web-disarm-client-uid ${{UGV_GATEWAY_UID}} \\
  --web-disarm-client-gid ${{UGV_OWNER_RPC_GID}} \\
  --inhibit-file /run/ugv-disarm-policy/inhibit \\
  --externalnav-observe-only \\
  --observe-brake-pwm \\
  --diagnostic-params \\
  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\
  --functional-brake-boot-id {BOOT}
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
"""
    DROPIN.write_text(dropin, encoding="utf-8")
    os.chmod(DROPIN, 0o644)
    run(["nginx", "-t"])
    run(["systemctl", "reload", "nginx"])
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "restart", "ugv-hmi.service"])
    time.sleep(2)
    # show status
    subprocess.call(["systemctl", "is-active", "ugv-hmi.service"])
    wait_owner()
    print("DEPLOY_OK", BOOT)


def motor_test(motor):
    before = telemetry()
    t0 = time.time()
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {"motor": motor, "throttle_pct": 5, "duration_s": 1},
    )
    print("MOTOR_REQ", motor, code, reply)
    if not reply.get("ok"):
        return dict(motor=motor, ok=False, reply=reply, before=before)
    # poll status / samples during ~1.5s
    samples = []
    end = time.time() + 1.6
    while time.time() < end:
        samples.append(telemetry())
        time.sleep(0.15)
    # wait action finished
    for _ in range(20):
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            break
        time.sleep(0.1)
    _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
    after = telemetry()
    # wait full stop rpm~0 both
    stop_at = None
    for _ in range(40):
        cur = telemetry()
        l_rpm = abs(float(cur["left"].get("rpm") or 0))
        r_rpm = abs(float(cur["right"].get("rpm") or 0))
        if l_rpm < 1 and r_rpm < 1:
            stop_at = time.time()
            after = cur
            break
        time.sleep(0.1)
    peak = {"left": {"duty": 0, "rpm": 0, "i": 0}, "right": {"duty": 0, "rpm": 0, "i": 0}}
    for s in samples + [after]:
        for side in ("left", "right"):
            peak[side]["duty"] = max(peak[side]["duty"], abs(float(s[side].get("duty") or 0)))
            peak[side]["rpm"] = max(peak[side]["rpm"], abs(float(s[side].get("rpm") or 0)))
            peak[side]["i"] = max(peak[side]["i"], abs(float(s[side].get("motor_current_a") or 0)))
    return dict(
        motor=motor,
        ok=bool(st.get("last", {}).get("ok")),
        status=st,
        before=before,
        after=after,
        peak=peak,
        stop_at=stop_at,
        elapsed_s=time.time() - t0,
        samples=len(samples),
    )


def cycle():
    result = {"boot": BOOT, "steps": []}
    prod = wait_owner()
    result["steps"].append({"production_after_deploy": {
        "stop_latch": prod.get("stop_latch"),
        "brake_release": prod.get("brake_release"),
        "web_brake": prod.get("web_brake"),
        "traction_readiness": prod.get("traction_readiness"),
    }})
    # PARAM_SET UGVB
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        code, reply = http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        result["steps"].append({"param_set": name, "code": code, "reply": reply})
        print("PARAM", name, code, reply)
        time.sleep(0.8)
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        result["steps"].append({"param_status": st.get("last")})
        if not (st.get("last") or {}).get("ok"):
            result["blocker"] = f"PARAM_SET_FAILED_{name}"
            return result
    # APPLY first for WEB MANUAL ready
    rid = uuid.uuid4().hex
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": rid})
    result["steps"].append({"apply": reply, "code": code})
    print("APPLY", code, reply)
    time.sleep(1.0)
    prod = production()
    result["steps"].append({"production_after_apply": {
        "web_brake": prod.get("web_brake"),
        "brake_release": prod.get("brake_release"),
    }})
    # RELEASE
    rid = uuid.uuid4().hex
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    result["steps"].append({"release": reply, "code": code})
    print("RELEASE", code, reply)
    if reply.get("state") != "REQUESTED" and not reply.get("ok"):
        result["blocker"] = f"RELEASE_BLOCKED:{reply.get('reason') or reply}"
        # try to APPLY and stop
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": uuid.uuid4().hex})
        return result
    time.sleep(1.0)
    # Motor C
    c = motor_test("C")
    result["steps"].append({"motor_C": c})
    print("MOTOR_C", json.dumps({k: c[k] for k in c if k != "before"}, ensure_ascii=False)[:800])
    if not c.get("ok") or c.get("stop_at") is None:
        result["blocker"] = "MOTOR_C_FAILED_OR_NO_STOP"
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": uuid.uuid4().hex})
        return result
    # confirm both stopped
    tel = telemetry()
    if abs(float(tel["left"]["rpm"] or 0)) >= 1 or abs(float(tel["right"]["rpm"] or 0)) >= 1:
        result["blocker"] = "WHEELS_NOT_STOPPED_BEFORE_D"
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": uuid.uuid4().hex})
        return result
    # Motor D
    d = motor_test("D")
    result["steps"].append({"motor_D": d})
    print("MOTOR_D", json.dumps({k: d[k] for k in d if k != "before"}, ensure_ascii=False)[:800])
    if not d.get("ok") or d.get("stop_at") is None:
        result["blocker"] = "MOTOR_D_FAILED_OR_NO_STOP"
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": uuid.uuid4().hex})
        return result
    # final APPLY
    rid = uuid.uuid4().hex
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": rid})
    result["steps"].append({"final_apply": reply, "code": code})
    time.sleep(1.0)
    result["final_production"] = production()
    result["final_telemetry"] = telemetry()
    result["ok"] = True
    return result


def main():
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--deploy-only", action="store_true")
    p.add_argument("--cycle-only", action="store_true")
    args = p.parse_args()
    if not args.cycle_only:
        deploy()
    if args.deploy_only:
        return
    result = cycle()
    out = Path("/tmp/day43-bench-result.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RESULT_FILE", out)
    print("OK" if result.get("ok") else f"BLOCKED:{result.get('blocker')}")


if __name__ == "__main__":
    main()
