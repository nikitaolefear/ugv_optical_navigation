#!/usr/bin/env python3
import json
import threading
import time
import urllib.error
import urllib.request
import uuid

BOOT = open("/proc/sys/kernel/random/boot_id").read().strip()


def http(method, url, data=None, timeout=5):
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
            return e.code, {"raw": raw.decode(errors="replace")[:400]}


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
    return http("GET", "http://127.0.0.1:8084/api/production-stop")[1]


def diagnostics():
    return http("GET", "http://127.0.0.1:8084/api/owner-diagnostics")[1]


class KeepLease(threading.Thread):
    def __init__(self, request_id):
        super().__init__(daemon=True)
        self.request_id = request_id
        self.stop_evt = threading.Event()
        self.last = None

    def run(self):
        while not self.stop_evt.wait(0.2):
            code, reply = http(
                "POST",
                "http://127.0.0.1:8084/api/bench/brakes/keep",
                {"request_id": self.request_id},
            )
            self.last = (code, reply)
            if reply.get("state") != "REQUESTED":
                # keep failing; continue trying briefly
                pass

    def stop(self):
        self.stop_evt.set()
        self.join(timeout=2)


def wait_stop(timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        tel = telemetry()
        if abs(float(tel["left"]["rpm"] or 0)) < 1 and abs(float(tel["right"]["rpm"] or 0)) < 1:
            return True, tel, time.time()
        time.sleep(0.1)
    return False, telemetry(), None


def motor_test(motor):
    before = telemetry()
    t0 = time.time()
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/motor-test",
        {"motor": motor, "throttle_pct": 5, "duration_s": 1},
    )
    samples = []
    end = time.time() + 1.5
    while time.time() < end:
        samples.append(telemetry())
        time.sleep(0.12)
    for _ in range(30):
        _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
        if st.get("pending") is None and st.get("last"):
            break
        time.sleep(0.05)
    _, st = http("GET", "http://127.0.0.1:8084/api/bench/motor-test/status")
    stopped, after, stop_at = wait_stop()
    peak = {"left": {"duty": 0.0, "rpm": 0.0, "i": 0.0}, "right": {"duty": 0.0, "rpm": 0.0, "i": 0.0}}
    for s in samples + [after]:
        for side in ("left", "right"):
            peak[side]["duty"] = max(peak[side]["duty"], abs(float(s[side].get("duty") or 0)))
            peak[side]["rpm"] = max(peak[side]["rpm"], abs(float(s[side].get("rpm") or 0)))
            peak[side]["i"] = max(peak[side]["i"], abs(float(s[side].get("motor_current_a") or 0)))
    return {
        "motor": motor,
        "req_code": code,
        "req": reply,
        "status": st,
        "before": before,
        "after": after,
        "peak": peak,
        "stopped": stopped,
        "stop_at": stop_at,
        "elapsed_s": time.time() - t0,
        "sample_count": len(samples),
    }


def main():
    result = {"boot": BOOT, "steps": []}
    prod = production()
    result["steps"].append({"start_web_brake": prod.get("web_brake"), "brake_release": prod.get("brake_release")})

    # ensure params
    for name, value in (("UGVB_SERVICE", 3.0), ("UGVB_APPLY_ONLY", 0.0)):
        code, reply = http("POST", "http://127.0.0.1:8084/api/bench/param-set", {"name": name, "value": value})
        result["steps"].append({"param_set": name, "code": code, "reply": reply})
        time.sleep(0.7)

    # APPLY
    rid_apply = str(uuid.uuid4())
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": rid_apply})
    result["steps"].append({"apply": reply, "code": code})
    time.sleep(0.8)

    # RELEASE + KEEP lease
    rid = str(uuid.uuid4())
    code, reply = http(
        "POST",
        "http://127.0.0.1:8084/api/bench/brakes/release",
        {"request_id": rid, "confirmed": True},
    )
    result["steps"].append({"release": reply, "code": code, "request_id": rid})
    print("RELEASE", code, reply, flush=True)
    if reply.get("state") != "REQUESTED":
        result["blocker"] = f"RELEASE_BLOCKED:{reply}"
        Path = __import__("pathlib").Path
        Path("/tmp/day43-bench-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
        print("BLOCKED", result["blocker"])
        return

    keep = KeepLease(rid)
    keep.start()
    time.sleep(0.5)
    result["steps"].append({"after_release_prod": production().get("web_brake"), "keep_last": keep.last})
    result["steps"].append({"brake_pwm": (diagnostics().get("brake_pwm") or {})})

    # Motor C
    c = motor_test("C")
    result["motor_C"] = c
    print("MOTOR_C ok", c.get("status", {}).get("last"), "peak", c.get("peak"), "stopped", c.get("stopped"), flush=True)
    if not c.get("stopped"):
        keep.stop()
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
        result["blocker"] = "NO_STOP_AFTER_C"
        __import__("pathlib").Path("/tmp/day43-bench-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2)
        )
        print("BLOCKED", result["blocker"])
        return

    # Motor D
    d = motor_test("D")
    result["motor_D"] = d
    print("MOTOR_D ok", d.get("status", {}).get("last"), "peak", d.get("peak"), "stopped", d.get("stopped"), flush=True)
    if not d.get("stopped"):
        keep.stop()
        http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": str(uuid.uuid4())})
        result["blocker"] = "NO_STOP_AFTER_D"
        __import__("pathlib").Path("/tmp/day43-bench-result.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2)
        )
        print("BLOCKED", result["blocker"])
        return

    keep.stop()
    # final APPLY
    rid_final = str(uuid.uuid4())
    code, reply = http("POST", "http://127.0.0.1:8084/api/bench/brakes/apply", {"request_id": rid_final})
    result["steps"].append({"final_apply": reply, "code": code})
    time.sleep(0.8)
    result["final_production"] = {
        "web_brake": production().get("web_brake"),
        "brake_release": production().get("brake_release"),
        "stop_latch": production().get("stop_latch"),
        "movement_allowed": production().get("movement_allowed"),
    }
    result["final_telemetry"] = telemetry()
    result["final_brake_pwm"] = diagnostics().get("brake_pwm")
    result["ok"] = True
    __import__("pathlib").Path("/tmp/day43-bench-result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2)
    )
    print("OK", flush=True)


if __name__ == "__main__":
    main()
