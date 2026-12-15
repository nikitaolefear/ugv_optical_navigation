import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request

UNIT = "ugv-hmi.service"
DROPIN = Path("/etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-service-mode.conf")
BOOT = "70186241-b128-4f9c-8ef1-1a6e9358c987"
INHIBIT = Path("/run/ugv-disarm-policy/inhibit")


def http(path, *, port=8084, post=False):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=b"{}" if post else None,
        headers={"Content-Type": "application/json"} if post else {},
    )
    with urllib.request.urlopen(request, timeout=3) as response:
        return json.load(response)


def check(active):
    status = http("/api/service/status")
    queue = http("/api/bench/motor-test/status")
    tel = http("/api/service/telemetry")
    stop = http("/api/production-stop")
    mode = http("/api/telemetry", port=8082)["flight_mode"]
    armed = tel["armed"]
    brake = tel["brake_pwm"]
    owner = subprocess.check_output(
        ["systemctl", "show", UNIT, "-p", "MainPID", "--value"], text=True
    ).strip()
    holders = subprocess.check_output(
        ["fuser", "/dev/ttyACM1"], stderr=subprocess.DEVNULL, text=True
    ).split()
    if (status["boot_id"] != BOOT or status["service_mode"] is not active
            or status["bench_enabled"] is not active or status["motor_test_active"] is not False
            or status["suppress_cutoff_tx"] is not False or status["release_keep_active"] is not False
            or queue["pending"] is not None or stop["stop_latch"] is not True
            or stop["movement_allowed"] is not False or not INHIBIT.is_file()
            or mode["state"] != "FRESH" or mode["value"]["custom_mode"] != 4
            or armed["state"] != "FRESH" or armed["value"] != "DISARMED"
            or brake["servo_state"] != "FRESH"
            or (brake["servo5_raw_us"], brake["servo6_raw_us"]) != (999, 999)
            or owner == "0" or holders != [owner]):
        raise RuntimeError("Protected SERVICE state did not match")
    return dict(owner=owner, status=status, queue=queue["pending"], mode=mode,
                armed=armed, pwm=[999, 999], stop=True, inhibit=True,
                movement=False, sole_serial=True)


def wait_inactive():
    deadline = time.monotonic() + 20
    while True:
        try:
            return check(False)
        except (OSError, RuntimeError, KeyError, subprocess.CalledProcessError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.4)


def write_dropin(data, original_stat):
    with tempfile.TemporaryDirectory(dir=DROPIN.parent) as scratch:
        staged = Path(scratch) / DROPIN.name
        staged.write_bytes(data)
        os.chown(staged, original_stat.st_uid, original_stat.st_gid)
        os.chmod(staged, original_stat.st_mode & 0o777)
        os.replace(staged, DROPIN)


def restart():
    subprocess.run(["systemctl", "daemon-reload"], check=True, timeout=10)
    subprocess.run(["systemctl", "restart", UNIT], check=True, timeout=20)
    return wait_inactive()


def main():
    if os.geteuid() or Path("/proc/sys/kernel/random/boot_id").read_text().strip() != BOOT:
        raise RuntimeError("Root and admitted boot required")
    print(json.dumps({"before": check(False)}), flush=True)
    original = DROPIN.read_bytes()
    meta = DROPIN.stat()
    expected = b"  --functional-brake-boot-id current-hold-only"
    if (original.count(expected) != 1 or b"--isolated-brake-cycle" in original
            or b"--brake-hold-only" not in original or b"--first-motion-traction" in original):
        raise RuntimeError("Unexpected HOLD-only drop-in")
    temporary = original.replace(
        expected,
        b"  --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL " + bytes([92, 10])
        + b"  --functional-brake-boot-id " + BOOT.encode(),
    )
    backup = Path(tempfile.mkdtemp(prefix="ugv-day44-web-manual.", dir="/var/lib"))
    (backup / "original.conf").write_bytes(original)
    print(json.dumps({"backup": str(backup)}), flush=True)
    write_dropin(temporary, meta)
    try:
        print(json.dumps({"web_manual": restart()}), flush=True)
        entered = http("/api/service/enter", post=True)
        if entered.get("ok") is not True:
            raise RuntimeError(f"SERVICE enter rejected: {entered}")
        print(json.dumps({"entered": check(True)}), flush=True)
        exited = http("/api/service/exit", post=True)
        if exited.get("ok") is not True:
            raise RuntimeError(f"SERVICE exit rejected: {exited}")
        print(json.dumps({"exited": wait_inactive()}), flush=True)
        diagnostics = http("/api/owner-diagnostics")
        print(json.dumps({"lua_messages": [
            x for x in diagnostics.get("statustext", [])
            if x.get("text", "").startswith("UGVB_HOLD_RX")
        ]}), flush=True)
    finally:
        write_dropin(original, meta)
        print(json.dumps({"restored": restart()}), flush=True)


if __name__ == "__main__":
    main()
