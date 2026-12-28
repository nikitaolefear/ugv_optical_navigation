#!/usr/bin/env python3
"""Local LIVE_READONLY E2E: Frontend -> Backend <- Adapter <- Owner fixture.

Never talks to Raspberry Pi, never opens serial/CAN/GPIO, never writes Owner.
"""
from __future__ import annotations

import hashlib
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
ADAPTER = REPO / "BETA1-OWNER-READONLY"
FRONTEND = REPO / "hmi" / "beta1-frontend"
BACKEND_ROOT = REPO / "deploy_snapshot_20261116" / "hmi" / "web_hmi"
PYTHON = sys.executable
TOKENS = {
    "BETA_OPERATOR": "operator-token-live-ro",
    "BETA_ENGINEER": "engineer-token-live-ro",
    "BETA_SIMULATOR": "simulator-token-live-ro",
}
DEMO_INSTALLER_SHA = "3ab09b39c1c4498585fdbb87a5fe1c56d99eec829d39d2e18052e0f4ecdaa5d9"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_http(url, timeout=8, token=None):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            request = urllib.request.Request(url, method="GET")
            if token:
                request.add_header("Authorization", "Bearer " + token)
            with urllib.request.urlopen(request, timeout=0.4) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError, urllib.error.HTTPError) as exc:
            last = exc
        time.sleep(0.05)
    raise SystemExit(f"TIMEOUT {url}: {last}")


def http(url, token=None, body=None, method=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        method=method or ("GET" if body is None else "POST"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    if token:
        request.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(request, timeout=2) as response:
            raw = response.read()
            payload = json.loads(raw) if raw and raw[:1] in (b"{", b"[") else raw
            return response.status, payload
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload = json.loads(raw) if raw else {}
        except ValueError:
            payload = {"raw": raw.decode("utf-8", "replace")}
        return exc.code, payload


def sha256(path):
    digest = hashlib.sha256()
    digest.update(Path(path).read_bytes())
    return digest.hexdigest()


def adapter_hardware_clean():
    banned = (
        "serial.Serial", "mavutil.mavlink_connection", "can.interface",
        "socketcan", "RPi.GPIO", "gpiozero", "lgpio", "open_passive(",
    )
    hits = []
    for path in (ADAPTER / "owner_readonly").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        for token in banned:
            if token in text:
                hits.append(f"{path.name}:{token}")
    return hits


def start(cmd, env, cwd):
    return subprocess.Popen(cmd, cwd=str(cwd), env=env)


def main():
    checks = {}
    installer_line = (REPO / "BETA1-INSTALLER" / "INSTALLER-SHA256.txt").read_text(encoding="utf-8").strip()
    checks["demo_installer_unchanged"] = installer_line.startswith(DEMO_INSTALLER_SHA)
    checks["adapter_no_hardware"] = adapter_hardware_clean() == []

    telemetry_port, owner_port = free_port(), free_port()
    backend_port, frontend_port = free_port(), free_port()
    runtime = Path(tempfile.mkdtemp(prefix="ugv-beta1-live-e2e-"))
    env = os.environ.copy()
    env.update(TOKENS)
    env.update({
        "UGV_BETA1_TRANSPORT": "LIVE_READONLY",
        "UGV_BETA1_PROFILE": "LIVE_READONLY",
        "UGV_BETA1_LIVE": "0",
        "UGV_HMI_PROFILE": "LIVE_READONLY",
        "BETA1_BACKEND_PORT": str(backend_port),
        "BETA1_DATA": str(runtime / "backend-data"),
        "BETA1_BACKEND_URL": f"http://127.0.0.1:{backend_port}/api/beta1",
        "UGV_BETA1_OWNER_TELEMETRY_URL": f"http://127.0.0.1:{telemetry_port}/api/telemetry",
        "UGV_BETA1_OWNER_STOP_URL": f"http://127.0.0.1:{owner_port}/api/production-stop",
        "UGV_BETA1_OWNER_DIAG_URL": f"http://127.0.0.1:{owner_port}/api/owner-diagnostics",
        "UGV_BETA1_OWNER_NAV_URL": f"http://127.0.0.1:{owner_port}/api/externalnav",
        "PYTHONPATH": str(ADAPTER) + os.pathsep + str(BACKEND_ROOT),
    })
    procs = []
    adapter_proc = None
    try:
        procs.append(start(
            [PYTHON, "-m", "owner_readonly.fixture_owner",
             "--telemetry-port", str(telemetry_port), "--owner-port", str(owner_port)],
            env, ADAPTER,
        ))
        wait_http(f"http://127.0.0.1:{telemetry_port}/api/telemetry")
        wait_http(f"http://127.0.0.1:{owner_port}/api/production-stop")
        cookie_status, _ = http(f"http://127.0.0.1:{telemetry_port}/api/telemetry")
        checks["fixture_telemetry_without_cookie"] = cookie_status == 200

        procs.append(start([PYTHON, "-m", "owner_readonly.start_backend"], env, ADAPTER))
        backend = f"http://127.0.0.1:{backend_port}/api/beta1"
        wait_http(backend + "/state", token=TOKENS["BETA_OPERATOR"])

        unauth_status, unauth_body = http(backend + "/state")
        checks["backend_auth_required"] = unauth_status == 401 and unauth_body.get("error", {}).get("code") == "unauthorized"

        empty_status, empty = http(backend + "/state", TOKENS["BETA_OPERATOR"])
        checks["unknown_before_owner"] = (
            empty_status == 200
            and empty.get("transport") == "LIVE_READONLY"
            and empty.get("fresh") is False
            and empty.get("power", {}).get("battery", {}).get("status") == "UNKNOWN"
            and empty.get("power", {}).get("battery", {}).get("voltage_v") is None
        )

        adapter_proc = start([PYTHON, "-m", "owner_readonly.start_adapter"], env, ADAPTER)
        procs.append(adapter_proc)
        procs.append(start(
            [PYTHON, str(FRONTEND / "serve.py"), "--host", "127.0.0.1",
             "--port", str(frontend_port), "--profile", "LIVE_READONLY",
             "--backend-port", str(backend_port)],
            env, FRONTEND,
        ))
        frontend = f"http://127.0.0.1:{frontend_port}"
        wait_http(frontend + "/hmi/profile")

        profile_status, profile = http(frontend + "/hmi/profile")
        checks["frontend_backend_source"] = (
            profile_status == 200
            and profile.get("profile") == "LIVE_READONLY"
            and profile.get("data_source") == "BACKEND_LIVE_READONLY"
            and profile.get("commands_allowed") is False
        )

        state = None
        deadline = time.time() + 8
        while time.time() < deadline:
            status, state = http(frontend + "/api/beta1/state")
            if status == 200 and isinstance(state, dict) and state.get("fresh") and state.get("transport") == "LIVE_READONLY":
                break
            time.sleep(0.1)
        else:
            raise SystemExit("FRAME_NOT_PUBLISHED")

        battery = (state.get("power") or {}).get("battery") or {}
        checks.update({
            "transport": state.get("transport") == "LIVE_READONLY",
            "disarmed": state.get("armed") is False,
            "apply": state.get("confirmed_brake") == "APPLY",
            "pwm": state.get("pwm_us") == 999,
            "physical_stop": state.get("stop") is True and state.get("stop_source") == "physical_owner",
            "traction_blocked": state.get("traction_allowed") is False,
            "battery_physical": battery.get("voltage_v") == 63.25,
            "no_demo_battery": battery.get("voltage_v") != 48.2,
            "readonly": (state.get("deployment") or {}).get("readonly") is True,
            "commands_blocked": (state.get("deployment") or {}).get("commands_blocked") is True,
        })

        for action in ("STOP", "ARM", "START", "RELEASE", "RESET", "SERVICE_ON"):
            status, body = http(frontend + "/api/beta1/commands", body={"action": action})
            checks[f"frontend_{action.lower()}_blocked"] = (
                status == 409 and isinstance(body, dict) and body.get("error", {}).get("code") == "readonly"
            )
        owner_status, _ = http(frontend + "/api/beta1/owner/request")
        checks["frontend_owner_hidden"] = owner_status == 403
        eng_status, _ = http(frontend + "/api/beta1/engineering/brakes/state")
        checks["frontend_engineering_auth"] = eng_status == 401
        backend_eng, backend_eng_body = http(backend + "/engineering/brakes/state", TOKENS["BETA_ENGINEER"])
        checks["engineering_blocked"] = (
            backend_eng == 503 and isinstance(backend_eng_body, dict)
            and backend_eng_body.get("error", {}).get("code") == "readonly"
        )

        adapter_proc.terminate()
        adapter_proc.wait(timeout=3)
        time.sleep(0.7)
        stale_status, stale = http(frontend + "/api/beta1/state")
        stale_battery = (stale.get("power") or {}).get("battery") or {}
        checks["owner_loss_stale"] = (
            stale_status == 200
            and stale.get("fresh") is False
            and stale_battery.get("status") == "STALE"
            and stale.get("transport") == "LIVE_READONLY"
            and stale_battery.get("voltage_v") != 48.2
        )
        checks["owner_loss_stop_unknown"] = stale.get("stop") is None
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()

    # Fail-closed cookie/auth on telemetry: 401 must not invent DEMO data.
    telemetry_port, owner_port = free_port(), free_port()
    backend_port = free_port()
    env = os.environ.copy()
    env.update(TOKENS)
    env.update({
        "UGV_BETA1_TRANSPORT": "LIVE_READONLY",
        "UGV_BETA1_PROFILE": "LIVE_READONLY",
        "UGV_BETA1_LIVE": "0",
        "BETA1_BACKEND_PORT": str(backend_port),
        "BETA1_DATA": str(runtime / "backend-auth-data"),
        "BETA1_BACKEND_URL": f"http://127.0.0.1:{backend_port}/api/beta1",
        "UGV_BETA1_OWNER_TELEMETRY_URL": f"http://127.0.0.1:{telemetry_port}/api/telemetry",
        "UGV_BETA1_OWNER_STOP_URL": f"http://127.0.0.1:{owner_port}/api/production-stop",
        "UGV_BETA1_OWNER_DIAG_URL": f"http://127.0.0.1:{owner_port}/api/owner-diagnostics",
        "UGV_BETA1_OWNER_NAV_URL": f"http://127.0.0.1:{owner_port}/api/externalnav",
        "PYTHONPATH": str(ADAPTER) + os.pathsep + str(BACKEND_ROOT),
        "UGV_BETA1_FIXTURE_TELEMETRY_AUTH": "1",
    })
    env.pop("UGV_BETA1_HMI_COOKIE", None)
    procs = []
    try:
        procs.append(start(
            [PYTHON, "-m", "owner_readonly.fixture_owner",
             "--telemetry-port", str(telemetry_port), "--owner-port", str(owner_port),
             "--telemetry-auth"],
            env, ADAPTER,
        ))
        wait_http(f"http://127.0.0.1:{owner_port}/api/production-stop")
        denied_status, _ = http(f"http://127.0.0.1:{telemetry_port}/api/telemetry")
        checks["telemetry_401_without_cookie"] = denied_status == 401
        procs.append(start([PYTHON, "-m", "owner_readonly.start_backend"], env, ADAPTER))
        backend = f"http://127.0.0.1:{backend_port}/api/beta1"
        wait_http(backend + "/state", token=TOKENS["BETA_OPERATOR"])
        procs.append(start([PYTHON, "-m", "owner_readonly.start_adapter"], env, ADAPTER))
        time.sleep(0.8)
        status, state = http(backend + "/state", TOKENS["BETA_OPERATOR"])
        battery = (state.get("power") or {}).get("battery") or {}
        checks["auth_fail_closed_no_demo"] = (
            status == 200
            and state.get("transport") == "LIVE_READONLY"
            and battery.get("voltage_v") != 48.2
            and battery.get("voltage_v") != 47.18
        )
        if state.get("fresh"):
            checks["auth_fail_closed_battery_unknown"] = battery.get("status") == "UNKNOWN"
        else:
            checks["auth_fail_closed_battery_unknown"] = battery.get("status") in {"UNKNOWN", "STALE"}
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
        for proc in procs:
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()

    failed = [name for name, ok in checks.items() if not ok]
    report = {"ok": not failed, "failed": failed, "checks": checks}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit("E2E_FAIL")
    print("E2E_PASS")


if __name__ == "__main__":
    main()
