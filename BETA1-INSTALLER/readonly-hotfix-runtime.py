import argparse
import base64
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request

CODE = Path("/opt/ugv-beta1-readonly/current/deploy_snapshot_20261116/hmi/web_hmi/beta1/controller.py")
SITE = Path("/etc/nginx/sites-enabled/ugv-beta1-readonly.conf")
ROOT = Path("/opt/.ugv-beta1-upgrade")
BACKUP = ROOT / "readonly-stop-hotfix"
UNIT = "ugv-beta1-readonly-backend.service"
PAYLOAD = base64.b64decode("@PAYLOAD@", validate=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(*args):
    subprocess.run(args, check=True)


def replace(path, data):
    original = path.stat()
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as file:
            os.fchown(file.fileno(), original.st_uid, original.st_gid)
            os.fchmod(file.fileno(), original.st_mode & 0o777)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def refresh():
    run("nginx", "-t")
    run("systemctl", "restart", UNIT)
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(20):
        try:
            with client.open("http://127.0.0.1:8766/api/beta1/state", timeout=1) as response:
                state = json.load(response)
            if state["transport"] == "LIVE_READONLY" and state["deployment"]["commands_blocked"]:
                break
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(1)
    else:
        raise RuntimeError("READONLY_HEALTH_FAILED")
    run("systemctl", "reload", "nginx")


def swap(code, site):
    previous = CODE.read_bytes(), SITE.read_bytes()
    try:
        replace(CODE, code)
        replace(SITE, site)
        refresh()
    except BaseException:
        replace(CODE, previous[0])
        replace(SITE, previous[1])
        refresh()
        raise


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "apply", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    parser.add_argument("--listen-address", default="192.168.110.60", type=ipaddress.IPv4Address)
    args = parser.parse_args()
    if sha(PAYLOAD) != "@NEW@":
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    compile(PAYLOAD, str(CODE), "exec")
    if args.verify:
        print("PAYLOAD_OK")
        return
    if os.geteuid() or ROOT.is_symlink() or ROOT.stat().st_uid or ROOT.stat().st_mode & 0o077:
        raise RuntimeError("REFUSE_TARGET")
    with (ROOT / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path in (CODE, SITE):
            if path.resolve(strict=True) != path or not path.is_file() or path.stat().st_uid:
                raise RuntimeError("REFUSE_LAYOUT")
        run("systemctl", "is-active", "--quiet", UNIT)
        if args.rollback:
            original = (BACKUP / "controller.py").read_bytes()
            original_site = (BACKUP / "site.conf").read_bytes()
            if sha(original) != "@OLD@" or sha(CODE.read_bytes()) != "@NEW@":
                raise RuntimeError("REFUSE_ROLLBACK_BASE")
            if sha(SITE.read_bytes()) != (BACKUP / "applied-site.sha256").read_text():
                raise RuntimeError("REFUSE_MODIFIED_SITE")
            swap(original, original_site)
            print("ROLLBACK_OK", BACKUP)
            return
        if sha(CODE.read_bytes()) != "@OLD@":
            raise RuntimeError("REFUSE_UNKNOWN_BASE")
        if args.listen_address.is_unspecified or args.listen_address.is_multicast:
            raise RuntimeError("REFUSE_LISTEN_ADDRESS")
        original_site = SITE.read_bytes()
        updated_site, count = re.subn(rb"(?m)^([ \t]*listen[ \t]+)8444 ssl;[ \t]*$",
                                     rb"\g<1>" + str(args.listen_address).encode() + b":8444 ssl;",
                                     original_site)
        if count != 1:
            raise RuntimeError("REFUSE_SITE_LAYOUT")
        BACKUP.mkdir(mode=0o700)
        (BACKUP / "controller.py").write_bytes(CODE.read_bytes())
        (BACKUP / "site.conf").write_bytes(original_site)
        (BACKUP / "applied-site.sha256").write_text(sha(updated_site))
        swap(PAYLOAD, updated_site)
        print("APPLY_OK", BACKUP)


if __name__ == "__main__":
    main()
