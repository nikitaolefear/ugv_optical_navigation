#!/usr/bin/env python3
"""DAY43: service enable + UGVB PARAM_SET + Lua restart + one RELEASE.

No Motor Test / ARM. Leaves KEEP lease running for operator L/R confirm.
Owner stop_latch stays true (WEB MANUAL). Owner production.reset is not used:
it is unavailable under hold-only / without hardwired interlock. Lua STOP is
cleared by the WEB MANUAL RESET_RELEASE wire after scripting restart into
UGVB_SERVICE=3.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BOOT = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
PAYLOAD_STOP = Path("/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test")
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf")
TMP = Path("/tmp/day43-bench-deploy")
RESULT = Path("/tmp/day43-stop-clear-release.json")
KEEP_PID = Path("/tmp/day43-keep-lease.pid")


def run(cmd):
    print("+", " ".join(cmd), flush=True)
    subprocess.check_call(cmd)


def http(method, url, data=None, timeout=8):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw.decode() or "{}")
        except Exception:
            return e.code, {"raw": raw.decode(errors="replace")[:500]}


def wait_owner(timeout=40):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            code, d = http("GET", "http://127.0.0.1:8084/api/production-stop")
            if code == 200 and isinstance(d, dict) and "stop_latch" in d:
                return d
        except Exception:
            pass
        time.sleep(0.5)
    raise SystemExit("OWNER_NOT_READY")


def production():
    return http("GET", "http://127.0.0.1:8084/api/production-stop")[1]


def diagnostics():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")[1]


def telemetry():
    return http("GET", "http://127.0.0.1:8082/api/telemetry")[1]


def brake_pwm():
    return (diagnostics().get("brake_pwm") or {})


def ugvb_params():
    params = diagnostics().get("parameters") or {}
    out = {}
    for name in ("UGVB_SERVICE", "UGVB_APPLY_ONLY", "UGVB_CH_APPLY", "UGVB_CH_RELEASE", "RC_OPTIONS"):
        row = params.get(name) or {}
        out[name] = row.get("value")
    return out


def wait_param(name, expected, timeout=25):
    deadline = time.time() + timeout
    while time.time() < deadline:
        cur = ugvb_params().get(name)
        if cur == expected or cur == float(expected):
            return True, cur
        time.sleep(0.4)
    return False, ugvb_params().get(name)


def wait_bench_done(timeout=8):
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            return st
        time.sleep(0.1)
    return http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")[1]


def wait_pwm_apply(timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        pwm = brake_pwm()
        if pwm.get("servo5_raw_us") == 999 and pwm.get("servo6_raw_us") == 999:
            return pwm
        time.sleep(0.3)
    return brake_pwm()


def wait_web_ready(timeout=45):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        prod = production()
        last = {
            "brake_release": prod.get("brake_release"),
            "web_brake": prod.get("web_brake"),
            "stop_latch": prod.get("stop_latch"),
        }
        phase = prod.get("brake_release")
        blocker = (prod.get("web_brake") or {}).get("release_blocker")
        if phase == "BENCH_READY" and not blocker:
            return True, last
        time.sleep(0.4)
    return False, last


def wait_hold_rx_web(timeout=30):
    """After Lua restart into SERVICE=3, FUNCTIONAL receipts should stop."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        texts = diagnostics().get("statustext") or []
        recent = [t.get("text") for t in texts[-15:] if isinstance(t, dict)]
        functional = [t for t in recent if isinstance(t, str) and "UGVB_HOLD_RX FUNCTIONAL" in t]
        # WEB MANUAL does not emit FUNCTIONAL; absence after restart is expected.
        if not functional:
            return True, recent
        time.sleep(0.5)
    texts = diagnostics().get("statustext") or []
    return False, [t.get("text") for t in texts[-15:] if isinstance(t, dict)]


class KeepLease(threading.Thread):
    def __init__(self, request_id):
        super().__init__(daemon=True)
        self.request_id = request_id
        self.stop_evt = threading.Event()
        self.last = None
        self.ok_count = 0

    def run(self):
        while not self.stop_evt.wait(0.2):
            code, reply = http(
                "POST",
                "http://127.0.0.1:8084/api/bench/brakes/keep",
                {"request_id": self.request_id},
            )
            self.last = (code, reply)
            if reply.get("state") == "REQUESTED":
                self.ok_count += 1

    def stop(self):
        self.stop_evt.set()
        self.join(timeout=2)


def deploy():
    if os.geteuid() != 0:
        raise SystemExit("need root")
    bak = Path("/var/lib/ugv-day43-bench-backup")
    bak.mkdir(parents=True, exist_ok=True)
    for name in ("hold_runner.py", "server.py", "bench_motor_test.py"):
        src = PAYLOAD_STOP / name
        dst = bak / name
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)
    shutil.copy2(TMP / "bench_motor_test.py", PAYLOAD_STOP / "bench_motor_test.py")
    shutil.copy2(TMP / "live_hold_runner.py", PAYLOAD_STOP / "hold_runner.py")
    shutil.copy2(TMP / "live_server.py", PAYLOAD_STOP / "server.py")
    dropin = f"""# DAY43 bench service Owner — WEB MANUAL RELEASE (no Motor Test this step)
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
  --brake-hold-only \\
  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL \\
  --functional-brake-boot-id {BOOT}
WorkingDirectory=/var/lib/ugv-day30-4e59f5a/payload/owner
Environment=PYTHONPATH=/var/lib/ugv-day30-4e59f5a/payload/owner:/var/lib/ugv-day30-4e59f5a/payload/optical:/var/lib/ugv-day30-4e59f5a/payload
"""
    DROPIN.write_text(dropin, encoding="utf-8")
    os.chmod(DROPIN, 0o644)
    run(["systemctl", "daemon-reload"])
    run(["systemctl", "restart", "ugv-hmi.service"])
    time.sleep(3)
    subprocess.call(["systemctl", "is-active", "ugv-hmi.service"])
    wait_owner()
    print("DEPLOY_OK", BOOT, flush=True)


def param_set(name, value):
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/param-set",
        {"name": name, "value": value},
    )
    st = wait_bench_done()
    return {"code": code, "reply": reply, "status": st.get("last")}


def scripting_restart():
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/scripting-restart", {})
    st = wait_bench_done(timeout=12)
    return {"code": code, "reply": reply, "status": st.get("last")}


def main():
    result = {
        "boot": BOOT,
        "motor_test": False,
        "arm": False,
        "cutoff_disabled": False,
        "second_serial": False,
        "steps": [],
    }
    deploy()
    prod0 = production()
    result["steps"].append(
        {
            "after_deploy": {
                "stop_latch": prod0.get("stop_latch"),
                "reset_available": prod0.get("reset_available"),
                "blocking_reasons": prod0.get("blocking_reasons"),
                "web_brake": prod0.get("web_brake"),
                "brake_release": prod0.get("brake_release"),
            }
        }
    )
    _, reset_status = http("GET", "http://127.0.0.1:8084/api/bench/stop-reset-status")
    result["steps"].append({"owner_stop_reset_status": reset_status})
    print("STOP_RESET_STATUS", reset_status, flush=True)

    # Record factual Owner STOP RESET blockers — do not bypass.
    result["owner_stop_reset"] = {
        "attempted_clear_latch": False,
        "reason": (
            "WEB_MANUAL requires stop_latch=true; Owner production.reset is not "
            "registered under --brake-hold-only and needs hardwired interlock "
            "(NATIVE_ELRS_INTERLOCK_UNVERIFIED). Lua STOP is cleared by "
            "RESET_RELEASE wire after scripting restart into UGVB_SERVICE=3."
        ),
        "status": reset_status,
    }

    # Ensure APPLY PWM before profile change
    result["steps"].append({"pwm_before_params": wait_pwm_apply()})

    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        step = param_set(name, value)
        result["steps"].append({"param_set": name, **step})
        print("PARAM", name, step, flush=True)
        if not (step.get("status") or {}).get("ok"):
            result["blocker"] = f"PARAM_SET_FAILED_{name}"
            RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            raise SystemExit(result["blocker"])
        ok, cur = wait_param(name, value)
        result["steps"].append({"param_readback": name, "ok": ok, "value": cur})
        if not ok:
            result["blocker"] = f"PARAM_READBACK_FAILED_{name}"
            RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
            raise SystemExit(result["blocker"])

    # Lua restart so SERVICE=3 takes effect (avoids profile_changed forever-APPLY).
    pwm_pre = wait_pwm_apply()
    result["steps"].append({"pwm_before_lua_restart": pwm_pre})
    if not (pwm_pre.get("servo5_raw_us") == 999 and pwm_pre.get("servo6_raw_us") == 999):
        result["blocker"] = "PWM_NOT_APPLY_BEFORE_LUA_RESTART"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    sr = scripting_restart()
    result["steps"].append({"scripting_restart": sr})
    print("LUA_RESTART", sr, flush=True)
    if not (sr.get("status") or {}).get("ok"):
        result["blocker"] = "SCRIPTING_RESTART_FAILED"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    time.sleep(3.0)
    pwm_post = wait_pwm_apply()
    result["steps"].append({"pwm_after_lua_restart": pwm_post, "params": ugvb_params()})
    hold_ok, hold_texts = wait_hold_rx_web()
    result["steps"].append({"hold_rx_after_restart": {"functional_gone": hold_ok, "recent": hold_texts}})

    # APPLY then wait BENCH_READY
    rid_apply = str(uuid.uuid4())
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/apply",
        {"request_id": rid_apply},
    )
    result["steps"].append({"apply": {"code": code, "reply": reply}})
    print("APPLY", code, reply, flush=True)
    time.sleep(1.0)

    ready, ready_snap = wait_web_ready()
    result["steps"].append({"web_ready": ready, "snap": ready_snap})
    print("WEB_READY", ready, ready_snap, flush=True)
    if not ready:
        result["blocker"] = f"WEB_NOT_READY:{ready_snap}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    # One RELEASE + KEEP lease (must stay alive for physical confirm)
    rid = str(uuid.uuid4())
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    result["steps"].append({"release": {"code": code, "reply": reply, "request_id": rid}})
    print("RELEASE", code, reply, flush=True)
    if reply.get("state") != "REQUESTED":
        result["blocker"] = f"RELEASE_BLOCKED:{reply}"
        RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(result["blocker"])

    keep = KeepLease(rid)
    keep.start()
    # Persist KEEP helper for operator window
    helper = Path("/tmp/day43-keep-lease.py")
    helper.write_text(
        f"""#!/usr/bin/env python3
import json, time, urllib.request
RID={rid!r}
while True:
    body=json.dumps({{"request_id": RID}}).encode()
    req=urllib.request.Request("http://127.0.0.1:8084/api/bench/brakes/keep", data=body, method="POST")
    req.add_header("Content-Type","application/json")
    try:
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:
        pass
    time.sleep(0.2)
""",
        encoding="utf-8",
    )
    proc = subprocess.Popen(
        ["/usr/bin/python3", str(helper)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    KEEP_PID.write_text(str(proc.pid), encoding="ascii")

    # Wait for PWM leave 999
    released = False
    samples = []
    deadline = time.time() + 12
    while time.time() < deadline:
        pwm = brake_pwm()
        samples.append(dict(pwm, t=time.time()))
        s5, s6 = pwm.get("servo5_raw_us"), pwm.get("servo6_raw_us")
        if s5 not in (None, 999) and s6 not in (None, 999) and s5 != 999 and s6 != 999:
            released = True
            break
        time.sleep(0.25)

    tel = telemetry()
    vr = tel.get("vesc_rtdata") or {}
    final_prod = production()
    final_pwm = brake_pwm()
    result["release_pwm"] = {
        "released": released,
        "servo5_raw_us": final_pwm.get("servo5_raw_us"),
        "servo6_raw_us": final_pwm.get("servo6_raw_us"),
        "brake_command": final_pwm.get("brake_command"),
        "samples": len(samples),
    }
    result["final"] = {
        "stop_latch": final_prod.get("stop_latch"),
        "brake_release": final_prod.get("brake_release"),
        "web_brake": final_prod.get("web_brake"),
        "movement_allowed": final_prod.get("movement_allowed"),
        "armed": tel.get("armed"),
        "sole_serial": vr.get("sole_serial_owner"),
        "params": ugvb_params(),
        "keep_ok_count": keep.ok_count,
        "keep_pid": proc.pid,
    }
    result["emergency_stop_path"] = {
        "owner_stop_latch_kept": final_prod.get("stop_latch") is True,
        "gpio_front": (final_prod.get("contacts") or {}).get("FRONT"),
        "program_path": "GPIO17 PRESSED -> WebManual cancel_service/APPLY + latch_for_brake",
        "physical_path": "independent power-cut (operator previously confirmed; not retested)",
        "cutoff_code_disabled": False,
    }
    if not released:
        result["blocker"] = (
            f"PWM_STILL_APPLY:{final_pwm.get('servo5_raw_us')}/"
            f"{final_pwm.get('servo6_raw_us')}"
        )
    result["ok"] = bool(released)
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RESULT", json.dumps(result["release_pwm"], ensure_ascii=False), flush=True)
    print("FINAL", json.dumps(result["final"], ensure_ascii=False), flush=True)
    if not released:
        # stop keep and APPLY for safety
        keep.stop()
        try:
            os.kill(proc.pid, 15)
        except OSError:
            pass
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
        raise SystemExit(result["blocker"])
    # Leave KEEP running for operator physical confirm.
    print("AWAITING_OPERATOR_L_R_CONFIRM keep_pid=", proc.pid, flush=True)


if __name__ == "__main__":
    main()
