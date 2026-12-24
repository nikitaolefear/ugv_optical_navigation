#!/usr/bin/env python3
"""One-command Windows DEMO stack: Backend + simulator + Frontend + plant console.

Does not install on Raspberry Pi. Does not switch DEMO to LIVE.
Does not modify CODEX LOCAL or CURSOR №1 sources.
Frontend serve.py proxies only 127.0.0.1:5051, so the integrated Backend uses 5051.
"""
from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNTIME = HERE / "runtime"
TOGETHER_BACKEND = HERE.parent / "deploy_snapshot_20261116" / "hmi" / "web_hmi"
TOGETHER_FRONTEND = HERE.parent / "hmi" / "beta1-frontend"
BACKEND_ROOT = Path(os.environ.get(
    "BETA1_BACKEND_ROOT",
    str(TOGETHER_BACKEND) if (TOGETHER_BACKEND / "beta1").is_dir() else
    r"C:\Users\user\UGV-Day30\beta1-hmi-backend\deploy_snapshot_20261116\hmi\web_hmi",
))
FRONTEND_ROOT = Path(os.environ.get(
    "BETA1_FRONTEND_ROOT",
    str(TOGETHER_FRONTEND) if (TOGETHER_FRONTEND / "serve.py").is_file() else
    r"C:\Users\user\UGV-Day30\ugv-beta1-hmi-frontend\hmi\beta1-frontend",
))
PYTHON = os.environ.get(
    "BETA1_PYTHON",
    str(Path(r"C:\Users\user\UGV-Day30\beta1-hmi-backend\.venv\Scripts\python.exe")),
)
if not Path(PYTHON).is_file():
    PYTHON = sys.executable


def lan_ips() -> list[str]:
    found = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip not in found and not ip.startswith("127."):
                found.append(ip)
    except OSError:
        pass
    return found or ["127.0.0.1"]


def tokens() -> dict:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    path = RUNTIME / "tokens.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    body = {
        "operator": secrets.token_hex(16),
        "engineer": secrets.token_hex(16),
        "simulator": secrets.token_hex(16),
    }
    path.write_text(json.dumps(body, indent=2), encoding="utf-8")
    return body


def port_busy(port: int) -> bool:
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", int(port)))
        return False
    except OSError:
        return True
    finally:
        sock.close()


def wait_http(url: str, headers: dict, timeout=20) -> None:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=1) as resp:
                if resp.status < 500:
                    return
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(0.2)
    raise SystemExit(f"WAIT_FAIL {url}: {last}")


def main() -> int:
    tok = tokens()
    env = os.environ.copy()
    env.update({
        "BETA_OPERATOR": tok["operator"],
        "BETA_ENGINEER": tok["engineer"],
        "BETA_SIMULATOR": tok["simulator"],
        "BETA1_BACKEND_ROOT": str(BACKEND_ROOT),
        "BETA1_PROFILE": str(HERE / "profile_corridor_25m.json"),
        "BETA1_DATA": str(RUNTIME / "backend-data"),
        "BETA1_BIND": "127.0.0.1" if (BACKEND_ROOT / "beta1" / "demo_cycles.py").is_file() else "0.0.0.0",
        "BETA1_BACKEND_PORT": os.environ.get("BETA1_BACKEND_PORT", "5051"),
        "BETA1_UI_PORT": os.environ.get("BETA1_UI_PORT", "5062"),
        "BETA1_FRONTEND_PORT": os.environ.get("BETA1_FRONTEND_PORT", "8765"),
        "PYTHONPATH": str(HERE) + os.pathsep + str(BACKEND_ROOT),
    })
    backend_port = env["BETA1_BACKEND_PORT"]
    ui_port = env["BETA1_UI_PORT"]
    frontend_port = env["BETA1_FRONTEND_PORT"]
    frontend_ok = FRONTEND_ROOT.is_dir() and (FRONTEND_ROOT / "serve.py").is_file()
    busy = []
    if port_busy(int(backend_port)):
        busy.append(f"backend={backend_port}")
    if port_busy(int(ui_port)):
        busy.append(f"ui={ui_port}")
    if frontend_ok and port_busy(int(frontend_port)):
        busy.append(f"frontend={frontend_port}")
    if busy:
        raise SystemExit(
            "PORT_BUSY " + " ".join(busy) + ". "
            "Опублікований Frontend CURSOR №1 проксує лише 127.0.0.1:5051. "
            "Зупиніть процес, який уже слухає цей порт, і повторіть запуск."
        )
    procs = []
    try:
        procs.append(subprocess.Popen(
            [PYTHON, str(HERE / "beta1_simulator" / "backend_boot.py")],
            cwd=str(HERE), env=env,
        ))
        wait_http(
            f"http://127.0.0.1:{backend_port}/api/beta1/state",
            {"Authorization": "Bearer " + tok["operator"]},
        )
        procs.append(subprocess.Popen(
            [PYTHON, str(HERE / "run_owner_ui.py")],
            cwd=str(HERE), env=env,
        ))
        wait_http(f"http://127.0.0.1:{ui_port}/demo/plant", {})
        frontend_note = "CURSOR №1 Frontend не знайдено. Використайте DEMO-консоль симулятора."
        if frontend_ok:
            frontend_env = env.copy()
            frontend_env.pop("BETA_ENGINEER", None)
            frontend_env.pop("BETA_SIMULATOR", None)
            procs.append(subprocess.Popen(
                [PYTHON, str(FRONTEND_ROOT / "serve.py"), "--host", "0.0.0.0", "--port", str(frontend_port)],
                cwd=str(FRONTEND_ROOT), env=frontend_env,
            ))
            wait_http(f"http://127.0.0.1:{frontend_port}/", {})
            frontend_note = (
                f"Frontend CURSOR №1: http://127.0.0.1:{frontend_port}/ "
                f"(проксі /api/beta1 → 127.0.0.1:5051)"
            )
        print("=== UGV №1 WEB HMI BETA 1.0 · DEMO ===")
        print("Транспорт: DEMO. Автоматичного переходу на LIVE немає.")
        print("Симулятор не є доказом фізичного приймання ровера.")
        print(f"Backend API:  http://127.0.0.1:{backend_port}/api/beta1/state")
        print(f"DEMO консоль: http://127.0.0.1:{ui_port}/")
        print(frontend_note)
        for ip in lan_ips():
            print(f"LAN Backend:  http://{ip}:{backend_port}/api/beta1/state")
            print(f"LAN консоль:  http://{ip}:{ui_port}/")
            if frontend_ok:
                print(f"LAN Frontend: http://{ip}:{frontend_port}/")
        print("Зупинка: Ctrl+C")
        while True:
            for proc in procs:
                if proc.poll() is not None:
                    raise SystemExit(f"PROCESS_EXIT {proc.pid} code={proc.returncode}")
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Зупинка DEMO стека.")
        return 0
    finally:
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
        time.sleep(0.4)
        for proc in procs:
            if proc.poll() is None:
                proc.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
