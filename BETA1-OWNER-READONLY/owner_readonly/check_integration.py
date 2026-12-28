#!/usr/bin/env python3
"""Local LIVE_READONLY integration check. Uses fixture Owner, never the Pi."""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve()
PACKAGE = HERE.parents[1]
REPO = PACKAGE.parent
PYTHON = sys.executable
TOKENS = {
    "BETA_OPERATOR": "operator-token-live-ro",
    "BETA_ENGINEER": "engineer-token-live-ro",
    "BETA_SIMULATOR": "simulator-token-live-ro",
}


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_http(url, timeout=8):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.4) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = exc
        time.sleep(0.05)
    raise SystemExit(f"TIMEOUT {url}: {last}")


def api(base, path, token, body=None, method=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        base + path,
        data=data,
        method=method or ("GET" if body is None else "POST"),
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        payload = json.loads(raw) if raw else {}
        return exc.code, payload


def main():
    telemetry_port, owner_port, backend_port = free_port(), free_port(), free_port()
    runtime = Path(tempfile.mkdtemp(prefix="ugv-beta1-readonly-"))
    env = os.environ.copy()
    env.update(TOKENS)
    env.update({
        "UGV_BETA1_TRANSPORT": "LIVE_READONLY",
        "UGV_BETA1_PROFILE": "LIVE_READONLY",
        "UGV_BETA1_LIVE": "0",
        "BETA1_BACKEND_PORT": str(backend_port),
        "BETA1_DATA": str(runtime / "backend-data"),
        "BETA1_BACKEND_URL": f"http://127.0.0.1:{backend_port}/api/beta1",
        "UGV_BETA1_OWNER_TELEMETRY_URL": f"http://127.0.0.1:{telemetry_port}/api/telemetry",
        "UGV_BETA1_OWNER_STOP_URL": f"http://127.0.0.1:{owner_port}/api/production-stop",
        "UGV_BETA1_OWNER_DIAG_URL": f"http://127.0.0.1:{owner_port}/api/owner-diagnostics",
        "UGV_BETA1_OWNER_NAV_URL": f"http://127.0.0.1:{owner_port}/api/externalnav",
        "PYTHONPATH": str(PACKAGE) + os.pathsep + str(REPO / "deploy_snapshot_20261116" / "hmi" / "web_hmi"),
    })
    procs = []
    try:
        procs.append(subprocess.Popen(
            [PYTHON, "-m", "owner_readonly.fixture_owner",
             "--telemetry-port", str(telemetry_port), "--owner-port", str(owner_port)],
            cwd=str(PACKAGE), env=env,
        ))
        wait_http(f"http://127.0.0.1:{telemetry_port}/api/telemetry")
        wait_http(f"http://127.0.0.1:{owner_port}/api/production-stop")
        procs.append(subprocess.Popen(
            [PYTHON, "-m", "owner_readonly.start_backend"],
            cwd=str(PACKAGE), env=env,
        ))
        base = f"http://127.0.0.1:{backend_port}/api/beta1"
        deadline = time.time() + 8
        while time.time() < deadline:
            try:
                status, _ = api(base, "/state", TOKENS["BETA_OPERATOR"])
                if status == 200:
                    break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                time.sleep(0.05)
        else:
            raise SystemExit("BACKEND_START_FAILED")
        procs.append(subprocess.Popen(
            [PYTHON, "-m", "owner_readonly.start_adapter"],
            cwd=str(PACKAGE), env=env,
        ))
        state = None
        deadline = time.time() + 8
        while time.time() < deadline:
            status, state = api(base, "/state", TOKENS["BETA_OPERATOR"])
            if status == 200 and state.get("fresh") and state.get("transport") == "LIVE_READONLY":
                break
            time.sleep(0.1)
        else:
            raise SystemExit("FRAME_NOT_PUBLISHED")
        checks = {
            "transport": state["transport"] == "LIVE_READONLY",
            "disarmed": state["armed"] is False,
            "apply": state["confirmed_brake"] == "APPLY",
            "pwm": state["pwm_us"] == 999,
            "stop": state["stop"] is True,
            "traction_blocked": state["traction_allowed"] is False,
            "readonly": state["deployment"]["readonly"] is True,
            "live_drive_false": state["deployment"]["live_drive_deployed"] is False,
            "battery": state["power"]["battery"].get("voltage_v") == 63.25,
            "vesc_c": state["power"]["vesc_c"].get("voltage_v") == 63.25,
            "vesc_d": state["power"]["vesc_d"].get("voltage_v") == 63.5,
        }
        arm_status, arm_body = api(base, "/commands", TOKENS["BETA_OPERATOR"], {"action": "ARM"})
        stop_status, stop_body = api(base, "/commands", TOKENS["BETA_OPERATOR"], {"action": "STOP"})
        checks["arm_blocked"] = arm_status == 409 and arm_body.get("error", {}).get("code") == "readonly"
        checks["stop_blocked"] = stop_status == 409 and stop_body.get("error", {}).get("code") == "readonly"
        unauth = urllib.request.Request(base + "/state", method="GET")
        try:
            urllib.request.urlopen(unauth, timeout=1)
            checks["auth_required"] = False
        except urllib.error.HTTPError as exc:
            checks["auth_required"] = exc.code == 401
        eng_status, _ = api(base, "/engineering/brakes/state", TOKENS["BETA_ENGINEER"])
        checks["engineering_blocked"] = eng_status == 503
        owner_status, _ = api(base, "/owner/request", TOKENS["BETA_OPERATOR"])
        checks["owner_hidden"] = owner_status == 403
        failed = [name for name, ok in checks.items() if not ok]
        report = dict(ok=not failed, failed=failed, checks=checks, state={
            "transport": state.get("transport"),
            "armed": state.get("armed"),
            "stop": state.get("stop"),
            "brake": state.get("confirmed_brake"),
            "pwm_us": state.get("pwm_us"),
            "battery_v": state["power"]["battery"].get("voltage_v"),
        })
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if failed:
            raise SystemExit("INTEGRATION_FAIL")
        print("INTEGRATION_PASS")
    finally:
        for proc in procs:
            proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
