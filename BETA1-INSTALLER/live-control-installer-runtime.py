import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import time
import urllib.request

ROOT = Path("/opt/ugv-beta1-control")
DATA = Path("/var/lib/ugv-beta1-control")
UNIT_DIR = Path("/etc/systemd/system")
SITE = Path("/etc/nginx/sites-enabled/ugv-beta1-control.conf")
AUTH = Path("/etc/nginx/ugv-beta1-readonly.htpasswd")
PYTHON = Path("/opt/ugv-beta1-readonly/venv/bin/python")
BACKEND = "ugv-beta1-control-backend.service"
FRONTEND = "ugv-beta1-control-frontend.service"
OWNER = "ugv-hmi.service"


def run(*args):
    subprocess.run(args, check=True)


def owner_identity():
    def show(prop):
        return subprocess.check_output(["systemctl", "show", OWNER, "-p", prop, "--value"],
                                       text=True).strip()
    command = show("ExecStart").split(" ; start_time=[", 1)[0]
    inhibit = Path("/run/ugv-disarm-policy/inhibit")
    pid = int(show("MainPID"))
    if (pid <= 1 or show("ActiveState") != "active"
            or not all(x in command for x in ("current-hold-only", "--brake-hold-only", "--externalnav-observe-only"))
            or any(x in command for x in ("--externalnav-tx", "--web-arm-boot-id", "--first-motion-traction"))
            or inhibit.is_symlink() or not inhibit.is_file()
            or inhibit.stat().st_uid or inhibit.stat().st_mode & 0o222):
        raise RuntimeError("REFUSE_OWNER_STATE")
    return pid, command


def preflight():
    for path in (ROOT, DATA, SITE, UNIT_DIR / BACKEND, UNIT_DIR / FRONTEND):
        if os.path.lexists(path):
            raise RuntimeError(f"REFUSE_EXISTING_DESTINATION {path}")
    if not PYTHON.is_file() or not AUTH.is_file():
        raise RuntimeError("REFUSE_MISSING_WSGI_OR_EXISTING_HTTP_AUTH")
    run(str(PYTHON), "-m", "gunicorn", "--version")
    for service in ("ugv-beta1-demo.target", "ugv-beta1-live-readonly.target"):
        run("systemctl", "is-active", "--quiet", service)
    for host, port in (("127.0.0.1", 5053), ("127.0.0.1", 8767), ("0.0.0.0", 8445)):
        with socket.socket() as test:
            try:
                test.bind((host, port))
            except OSError as exc:
                raise RuntimeError(f"REFUSE_PORT_{port}") from exc
    run("nginx", "-t")
    return owner_identity()


def unit(command, writable=False):
    return f"""[Unit]
Description=UGV Beta LIVE Control observation only
After=network.target

[Service]
User=ugvbeta1
Group=ugvbeta1
WorkingDirectory={ROOT}
EnvironmentFile=/etc/ugv-beta1/operator.env
Environment=BETA1_CONTROL_DATA={DATA}
ExecStart={PYTHON} {command}
Restart=on-failure
RestartSec=3
UMask=0077
NoNewPrivileges=yes
PrivateDevices=yes
DevicePolicy=closed
PrivateTmp=yes
ProtectHome=yes
ProtectSystem=strict
InaccessiblePaths=/etc/ugv-beta1
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
IPAddressDeny=any
IPAddressAllow=localhost
""" + (f"ReadWritePaths={DATA}\n" if writable else "")


def ssl_site(cert, key):
    for value in (cert, key):
        if not value or not re.fullmatch(r"/[A-Za-z0-9._/-]+", value) or not Path(value).is_file():
            raise RuntimeError("REFUSE_TLS_PATH")
    return f"""server {{
    listen 192.168.110.60:8445 ssl;
    server_name 192.168.110.60;
    ssl_certificate {cert};
    ssl_certificate_key {key};
    ssl_protocols TLSv1.2 TLSv1.3;
    allow 192.168.110.0/24;
    deny all;
    auth_basic "UGV LIVE Control";
    auth_basic_user_file {AUTH};
    location / {{
        proxy_pass http://127.0.0.1:8767;
        proxy_set_header Authorization "";
        proxy_set_header Host $host;
        add_header Cache-Control "no-store" always;
    }}
}}
"""


def health(identity):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(25):
        if owner_identity() != identity:
            raise RuntimeError("OWNER_IDENTITY_CHANGED")
        try:
            with client.open("http://127.0.0.1:8767/api/beta1/state", timeout=1) as response:
                state = json.load(response)
            if (state["transport"] == "LIVE_CONTROL" and state["fresh"] is True
                    and state["stop"] is True and state["armed"] is False
                    and state["deployment"]["live_owner_connected"] is True
                    and state["deployment"]["commands_blocked"] is True
                    and state["motion_ready"] is False
                    and state["protective_command_available"] is False
                    and state["ack"] is None):
                return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(1)
    raise RuntimeError("CONTROL_HEALTH_FAILED")


def install_files(entries, site, identity):
    import grp
    import pwd
    ROOT.mkdir(mode=0o755)
    files = {UNIT_DIR / BACKEND: unit("-m gunicorn --bind 127.0.0.1:5053 --workers 1 "
                                    "--pythonpath BETA1-LIVE-CONTROL start_backend:create_control_app()", True),
             UNIT_DIR / FRONTEND: unit("hmi/beta1-frontend/serve.py --host 127.0.0.1 --port 8767 "
                                      "--backend-port 5053 --profile LIVE_CONTROL"),
             SITE: site}
    fingerprints = {}
    try:
        DATA.mkdir(mode=0o700)
        os.chown(DATA, pwd.getpwnam("ugvbeta1").pw_uid, grp.getgrnam("ugvbeta1").gr_gid)
        for name, content in entries.items():
            path = ROOT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        for path, content in files.items():
            with path.open("x", encoding="ascii") as file:
                fingerprints[str(path)] = hashlib.sha256(content.encode()).hexdigest()
                file.write(content)
        run("nginx", "-t")
        run("systemctl", "daemon-reload")
        run("systemctl", "start", BACKEND, FRONTEND)
        health(identity)
        run("systemctl", "reload", "nginx")
        (ROOT / "ownership.json").write_text(json.dumps(fingerprints))
    except BaseException:
        remove_files(fingerprints, verify=False)
        raise


def remove_files(files, verify=True):
    allowed = {str(UNIT_DIR / BACKEND), str(UNIT_DIR / FRONTEND), str(SITE)}
    if not set(files) <= allowed:
        raise RuntimeError("REFUSE_ROLLBACK_LAYOUT")
    if verify and any(Path(p).is_symlink() or hashlib.sha256(Path(p).read_bytes()).hexdigest() != h
                      for p, h in files.items()):
        raise RuntimeError("REFUSE_CHANGED_DEPLOYMENT")
    units = [u for u in (FRONTEND, BACKEND) if str(UNIT_DIR / u) in files]
    if units:
        run("systemctl", "daemon-reload")
        run("systemctl", "stop", *units)
    for path in files:
        Path(path).unlink(missing_ok=True)
    run("systemctl", "daemon-reload")
    if str(SITE) in files:
        run("nginx", "-t")
        run("systemctl", "reload", "nginx")
    import tempfile
    archive = Path(tempfile.mkdtemp(prefix=".ugv-beta1-control-retired-", dir=ROOT.parent))
    ROOT.rename(archive / "code")
    if DATA.exists():
        data_archive = Path(tempfile.mkdtemp(prefix=".ugv-beta1-control-retired-", dir=DATA.parent))
        DATA.rename(data_archive / "data")


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    parser.add_argument("--cert")
    parser.add_argument("--key")
    args = parser.parse_args()
    blob = base64.b64decode("@PAYLOAD@", validate=True)
    if hashlib.sha256(blob).hexdigest() != "@DIGEST@":
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    entries = {}
    for name, data in json.loads(blob).items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
            raise RuntimeError("REFUSE_PAYLOAD_PATH")
        entries[name] = base64.b64decode(data, validate=True)
        if path.suffix == ".py":
            compile(entries[name], name, "exec")
    if args.verify:
        print("PAYLOAD_OK", len(entries))
        return
    if args.status:
        run("systemctl", "show", BACKEND, FRONTEND, OWNER, "-p", "Id", "-p", "ActiveState", "-p", "MainPID")
        return
    if (os.geteuid() or platform.machine() != "aarch64"
            or b"Raspberry Pi 5" not in Path("/proc/device-tree/model").read_bytes()
            or not re.search(r'(?m)^VERSION_ID="?13"?$', Path("/etc/os-release").read_text())):
        raise RuntimeError("REFUSE_TARGET")
    if args.preflight:
        print("PREFLIGHT_OK", preflight()[0])
        return
    with Path("/run/lock/ugv-beta1-live-control.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        identity = owner_identity()
        if args.apply:
            if preflight() != identity:
                raise RuntimeError("OWNER_IDENTITY_CHANGED")
            install_files(entries, ssl_site(args.cert, args.key), identity)
            print("APPLY_OK", identity[0])
        else:
            remove_files(json.loads((ROOT / "ownership.json").read_text()))
            if owner_identity() != identity:
                raise RuntimeError("OWNER_IDENTITY_CHANGED")
            print("ROLLBACK_OK", identity[0])


if __name__ == "__main__":
    main()
