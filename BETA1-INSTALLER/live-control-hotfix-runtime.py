import argparse
import base64
import fcntl
import grp
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import tempfile
import time
import urllib.request

ROOT = Path("/opt/ugv-beta1-control")
LOCK = Path("/run/lock/ugv-beta1-live-control.lock")
SITE = Path("/etc/nginx/sites-enabled/ugv-beta1-control.conf")
PROOF_NAME = ".observer-proxy.conf"
UNITS = ("ugv-beta1-control-backend.service", "ugv-beta1-control-frontend.service")
ANCHOR = b'        proxy_set_header Authorization "";\n'
SITE_BASE = rb"""server \{
    listen 192\.168\.110\.60:8445 ssl;
    server_name 192\.168\.110\.60;
    ssl_certificate /[A-Za-z0-9._/-]+;
    ssl_certificate_key /[A-Za-z0-9._/-]+;
    ssl_protocols TLSv1\.2 TLSv1\.3;
    allow 192\.168\.110\.0/24;
    deny all;
    auth_basic "UGV LIVE Control";
    auth_basic_user_file /etc/nginx/ugv-beta1-readonly\.htpasswd;
    location / \{
        proxy_pass http://127\.0\.0\.1:8767;
        proxy_set_header Authorization "";
        proxy_set_header Host \$host;
        add_header Cache-Control "no-store" always;
    \}
\}
"""


def nginx_layout():
    info = SITE.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
        raise RuntimeError(f"UNSAFE_SITE {SITE}")
    extra = (f"        include {ROOT / PROOF_NAME};\n"
             "        proxy_set_header X-UGV-Observer-User $remote_user;\n").encode("ascii")
    current = SITE.read_bytes()
    baseline = current.replace(ANCHOR + extra, ANCHOR, 1)
    if not re.fullmatch(SITE_BASE, baseline):
        raise RuntimeError(f"UNRECOGNIZED_8445_SITE {SITE}")
    patched = baseline.replace(ANCHOR, ANCHOR + extra, 1)
    return (baseline, patched), int(current == patched)


def proof_file(create=False):
    path = ROOT / PROOF_NAME
    gid = grp.getgrnam("ugvbeta1").gr_gid
    if create and not os.path.lexists(path):
        # Publish only a fully written proof, even if interrupted during setup.
        with tempfile.NamedTemporaryFile(dir=ROOT, delete=False) as file:
            temp = Path(file.name)
            try:
                file.write(f'proxy_set_header X-UGV-Observer-Proof "{secrets.token_hex(32)}";\n'.encode("ascii"))
                file.flush()
                os.fchown(file.fileno(), 0, gid)
                os.fchmod(file.fileno(), 0o640)
                os.fsync(file.fileno())
                os.link(temp, path)
            finally:
                temp.unlink(missing_ok=True)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_gid != gid
            or stat.S_IMODE(info.st_mode) != 0o640):
        raise RuntimeError("UNSAFE_OBSERVER_PROOF")
    match = re.fullmatch(rb'proxy_set_header X-UGV-Observer-Proof "([0-9a-f]{64})";\n',
                         path.read_bytes())
    if not match:
        raise RuntimeError("INVALID_OBSERVER_PROOF")
    return match[1].decode("ascii")


def systemctl(*args):
    return subprocess.check_output(("systemctl", *args), text=True).strip()


def load():
    blob = base64.b64decode("@PAYLOAD@", validate=True)
    if hashlib.sha256(blob).hexdigest() != "@DIGEST@":
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    entries = {}
    for name, pair in json.loads(blob).items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
            raise RuntimeError("INVALID_PAYLOAD_PATH")
        entries[path] = tuple(base64.b64decode(value, validate=True) for value in pair)
        if path.suffix == ".py":
            for content in entries[path]:
                compile(content, name, "exec")
    return entries


def layout(entries):
    states = {}
    for relative, (before, after) in entries.items():
        path = ROOT / relative
        for directory in path.parents:
            info = directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise RuntimeError(f"UNSAFE_DIRECTORY {directory}")
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise RuntimeError(f"UNSAFE_FILE {path}")
        content = path.read_bytes()
        if content == after:
            states[relative] = 1
        elif content == before:
            states[relative] = 0
        else:
            raise RuntimeError(f"UNRECOGNIZED_FILE {path}")
    return states


def check_units(require_active):
    for unit in UNITS:
        if systemctl("show", "-p", "WorkingDirectory", "--value", unit) != str(ROOT):
            raise RuntimeError(f"UNEXPECTED_UNIT {unit}")
        if require_active and systemctl("is-active", unit) != "active":
            raise RuntimeError(f"INACTIVE_UNIT {unit}")


def replace(path, content):
    info = path.stat()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            os.fchown(file.fileno(), info.st_uid, info.st_gid)
            os.fchmod(file.fileno(), stat.S_IMODE(info.st_mode))
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def health():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    last_error = None
    for _ in range(20):
        try:
            with opener.open("http://127.0.0.1:8767/api/beta1/state", timeout=1) as response:
                state = json.load(response)
            permissions = state["command_permissions"]
            if not (state["transport"] == "LIVE_CONTROL"
                    and state["deployment"]["commands_blocked"] is True
                    and state["motion_ready"] is False
                    and state["protective_command_available"] is False
                    and permissions and all(p.get("allowed") is False for p in permissions.values())):
                raise ValueError("STOPPED_CONTRACT_NOT_CONFIRMED")
            return
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            last_error = error
            time.sleep(.5)
    raise RuntimeError("LIVE_CONTROL_HEALTH_FAILED") from last_error


def check_role(proof=None):
    probes = [({}, None),
              ({"X-UGV-Observer-Proof": "0" * 64, "X-UGV-Observer-User": "forged"}, None)]
    if proof:
        probes.append(({"X-UGV-Observer-Proof": proof, "X-UGV-Observer-User": "local-check"}, "observer"))
    for headers, expected in probes:
        conn = http.client.HTTPConnection("127.0.0.1", 8767, timeout=4)
        try:
            conn.request("GET", "/hmi/profile", headers=headers)
            response = conn.getresponse()
            payload = json.loads(response.read(65536))
            if (response.status != 200 or payload.get("profile") != "LIVE_CONTROL"
                    or payload.get("role") != expected):
                raise RuntimeError("OBSERVER_ROLE_CHECK_FAILED")
        finally:
            conn.close()


def nginx_check():
    subprocess.run(("nginx", "-t"), check=True)


def change(entries, states, target, site, site_state, proof=None):
    try:
        for name, current in states.items():
            if current != target:
                replace(ROOT / name, entries[name][target])
        if site_state != target:
            replace(SITE, site[target])
        nginx_check()
        systemctl("restart", *UNITS)
        health()
        check_role(proof if target else None)
        systemctl("reload", "nginx")
    except BaseException:
        if site_state != target:
            replace(SITE, site[site_state])
        for name, current in states.items():
            if current != target:
                replace(ROOT / name, entries[name][current])
        systemctl("restart", *UNITS)
        nginx_check()
        systemctl("reload", "nginx")
        raise


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    entries = load()
    if args.verify:
        print("PAYLOAD_OK", len(entries))
        return
    if args.status:
        states = layout(entries)
        _, site_state = nginx_layout()
        print("HOTFIX_STATE", {frozenset({0}): "BASELINE", frozenset({1}): "APPLIED"}.get(
            frozenset((*states.values(), site_state)), "MIXED"))
        print(systemctl("show", "-p", "Id", "-p", "ActiveState", *UNITS))
        return
    if os.geteuid() != 0:
        raise RuntimeError("ROOT_REQUIRED")
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        states = layout(entries)
        check_units(require_active=not args.rollback)
        site, site_state = nginx_layout()
        proof = proof_file() if os.path.lexists(ROOT / PROOF_NAME) else None
        if args.preflight or args.apply:
            if len(set((*states.values(), site_state))) != 1:
                raise RuntimeError("MIXED_FILES_RUN_ROLLBACK")
            if site_state and not proof:
                raise RuntimeError("MISSING_OBSERVER_PROOF")
            health()
            nginx_check()
        if args.preflight:
            print("PREFLIGHT_OK")
        else:
            if args.apply and not proof:
                proof = proof_file(create=True)
            change(entries, states, int(args.apply), site, site_state, proof)
            if args.rollback and proof:
                (ROOT / PROOF_NAME).unlink()
            print("APPLY_OK" if args.apply else "ROLLBACK_OK")


if __name__ == "__main__":
    main()
