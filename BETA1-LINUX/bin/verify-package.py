#!/usr/bin/env python3
"""Local Linux release smoke test. Temporary DEMO data only; no hardware or ARM."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def run(*args, expected=0):
    result = subprocess.run(args, capture_output=True, text=True, timeout=25)
    assert result.returncode == expected, result.stdout + result.stderr
    return result.stdout


def http(port, path, token=None, body=None):
    headers = {"Authorization": "Bearer " + token} if token else {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    try:
        with OPENER.open(req, timeout=2) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def state(port=5051, token=None):
    status, body = http(port, "/api/beta1/state", token)
    assert status == 200, status
    return json.loads(body)


def wait_state(predicate, token):
    end = time.monotonic() + 12
    last = None
    while time.monotonic() < end:
        try:
            last = state(token=token)
            if predicate(last):
                return last
        except (OSError, AssertionError):
            pass
        time.sleep(.1)
    raise AssertionError("state not ready: " + repr(last))


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
            raise AssertionError("forced termination was required")


def main():
    assert importlib.metadata.version("flask") == "3.1.3"
    # The published Frontend proxy uses fixed local port 5051.
    for port in (5051, 8765):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", port))
    with tempfile.TemporaryDirectory(prefix="beta1-release-") as tmp:
        temp = Path(tmp)
        builder = ROOT / "BETA1-LINUX/bin/build-package.py"
        archive, second = temp / "release.tar.gz", temp / "repeat.tar.gz"
        run(sys.executable, str(builder), "--archive", str(archive))
        run(sys.executable, str(builder), "--archive", str(second))
        assert archive.read_bytes() == second.read_bytes()
        print("PASS reproducible archive", hashlib.sha256(archive.read_bytes()).hexdigest())
        extracted = temp / "source"
        extracted.mkdir()
        with tarfile.open(archive) as tar:
            tar.extractall(extracted, filter="data")
        installer = extracted / "BETA1-LINUX/bin/install.sh"
        staged = temp / "staging"
        # Detect corruption before creating destination files.
        asset = extracted / "hmi/beta1-frontend/static/app.js"
        original = asset.read_bytes()
        asset.write_bytes(original + b"\n// corrupt test\n")
        assert subprocess.run(["bash", str(installer), "--staging", str(staged)],
                              capture_output=True, timeout=15).returncode != 0
        assert not staged.exists()
        asset.write_bytes(original)
        run("bash", str(installer), "--staging", str(staged), "--enable-units", expected=2)
        assert not staged.exists()
        occupied = temp / "occupied"
        occupied.mkdir()
        marker = occupied / "keep.txt"
        marker.write_text("keep")
        run("bash", str(installer), "--staging", str(occupied), expected=2)
        assert marker.read_text() == "keep"
        print("PASS corrupted package, occupied staging and auto-enable refused before staging")
        run("bash", str(installer), "--staging", str(staged))
        root = staged / "opt/ugv-beta1"
        print(run(sys.executable, str(root / "BETA1-LINUX/bin/build-package.py"), "--verify").strip())
        etc = staged / "etc/ugv-beta1"
        tokens = dict(line.split("=", 1) for line in (etc / "tokens.env").read_text().splitlines() if line)
        for role in ("operator", "engineer", "simulator"):
            role_file = etc / (role + ".env")
            assert role_file.stat().st_mode & 0o777 == 0o600
            assert set(dict(line.split("=", 1) for line in role_file.read_text().splitlines())) == {"BETA_" + role.upper()}
        assert not (root / "BETA1-LINUX/runtime").exists()
        assert not (root / "BETA1-SIMULATOR/runtime").exists()
        print("PASS staged layout, isolated token files, no runtime data in package")

        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("BETA1_", "BETA_", "UGV_BETA1_"))}
        if env.get("PYTHONPATH"):
            # Child cwd is the staged copy: keep any explicitly provided local dependency paths.
            env["PYTHONPATH"] = os.pathsep.join(str(Path(path).resolve())
                                                for path in env["PYTHONPATH"].split(os.pathsep) if path)
        env.update(UGV_BETA1_ROOT=str(root), UGV_BETA1_PROFILE="DEMO",
                   UGV_BETA1_TRANSPORT="DEMO", UGV_BETA1_LIVE="0",
                   BETA1_DATA=str(staged / "var/lib/ugv-beta1/backend-data"),
                   BETA1_BIND="127.0.0.1", BETA1_BACKEND_PORT="5051",
                   BETA1_BACKEND_URL="http://127.0.0.1:5051")
        processes = []
        def launch(label, *args, role_tokens):
            log = (temp / (label + ".log")).open("wb")
            try:
                proc = subprocess.Popen([sys.executable, *map(str, args)], cwd=root,
                                        env=dict(env, **role_tokens), stdout=log, stderr=log)
            finally:
                log.close()
            processes.append(proc)
            return proc

        op = tokens["BETA_OPERATOR"]
        backend_script = root / "BETA1-LINUX/bin/start_backend.py"
        try:
            backend = launch("backend", backend_script, role_tokens=tokens)
            wait_state(lambda s: s["transport"] == "DEMO", op)
            launch("owner", root / "BETA1-LINUX/bin/start_simulator_owner.py",
                   role_tokens={"BETA_SIMULATOR": tokens["BETA_SIMULATOR"]})
            launch("frontend", root / "hmi/beta1-frontend/serve.py", "--host", "127.0.0.1",
                   "--port", "8765", role_tokens={k: tokens[k] for k in ("BETA_OPERATOR", "BETA_ENGINEER")})
            ready = wait_state(lambda s: s["fresh"], op)
            assert ready["cycle_supported"] is True
            assert ready["stop_diagnostic"] is None
            assert ready["last_stop_diagnostic"] is None
            assert ready["armed"] is False and not ready["traction_allowed"]
            assert ready["confirmed_brake"] == "APPLY"
            assert ready["deployment"]["live_confirmed"] is False
            assert set(ready["power"]) >= {"battery", "vesc_c", "vesc_d"}
            # Wait for proxy listener, then validate route isolation.
            end = time.monotonic() + 8
            while True:
                try:
                    code, page = http(8765, "/")
                    break
                except OSError:
                    if time.monotonic() >= end:
                        raise
                    time.sleep(.1)
            assert code == 200 and b"h-stop-diagnostic" in page
            assert http(8765, "/api/beta1/owner/request")[0] == 403
            assert http(5051, "/api/beta1/engineering/brakes/calibration", op)[0] == 403
            proxy = state(8765)
            assert proxy["cycle_supported"] and proxy["transport"] == "DEMO"
            assert json.loads(http(8765, "/hmi/engineering/session")[1])["authorized"] is False
            assert (Path(env["BETA1_DATA"]) / "brakes.sqlite").is_file()
            print("PASS clean startup: DEMO, cycle supported, telemetry + HMI, DISARMED, APPLY, no traction")
            print("PASS Frontend proxy and operator/engineering isolation")
            # Explicit STOP while already DISARMED, never ARM/START; normal SIGTERM must flush.
            assert http(5051, "/api/beta1/commands", op, {"action":"STOP"})[0] == 202
            incident = wait_state(lambda s: s["stop"] and not s["pending"], op)["stop_diagnostic"]
            assert incident["reason"] == "STOP"
            stop(backend)
            assert backend.returncode == 0
            backend = launch("backend-restart", backend_script, role_tokens=tokens)
            after = wait_state(lambda s: s["fresh"] and s["stop"] and not s["pending"], op)
            assert after["stop_diagnostic"]["reason"] == "restart"
            assert after["last_stop_diagnostic"] == incident
            assert after["armed"] is False and not after["traction_allowed"]
            events = json.loads(http(5051, "/api/beta1/logs/operator?category=command", op)[1])
            assert all(e["details"]["action"] == "STOP" for e in events)
            print("PASS graceful restart: incident retained, restart STOP, no ARM/START/RELEASE")
        except Exception:
            for log in sorted(temp.glob("*.log")):
                print(log.name, log.read_text(errors="replace")[-2500:], file=sys.stderr)
            raise
        finally:
            shutdown_errors = []
            for proc in reversed(processes):
                try:
                    stop(proc)
                except Exception as exc:
                    shutdown_errors.append(str(exc))
            assert not shutdown_errors, shutdown_errors
        print("PASS all temporary DEMO processes stopped")


if __name__ == "__main__":
    main()
