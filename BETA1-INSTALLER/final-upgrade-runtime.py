
import fcntl
import json
import signal
import urllib.request

PREFIX = Path("/opt/ugv-beta1-readonly")
LOCK = Path("/run/lock/ugv-beta1-final-upgrade.lock")
TARGET = "ugv-beta1-live-readonly.target"
SERVICES = tuple("ugv-beta1-readonly-" + role + ".service"
                 for role in ("backend", "adapter", "frontend"))
UNIT_DIR = Path("/etc/systemd/system")
SITE = Path("/etc/nginx/sites-enabled/ugv-beta1-readonly.conf")
DATA = Path("/var/lib/ugv-beta1/live-readonly/backend-data")
CREDS = Path("/etc/nginx/ugv-beta1-readonly.htpasswd")


def existing(path):
    return os.path.lexists(path)


def preflight():
    if (os.geteuid() != 0 or sys.platform != "linux" or platform.machine() != "aarch64"
            or b"Raspberry Pi 5" not in Path("/proc/device-tree/model").read_bytes()
            or not re.search(r'(?m)^VERSION_ID="?13"?$', Path("/etc/os-release").read_text())):
        raise RuntimeError("REFUSE_TARGET")
    marker = ETC / "CONTROLLED-INSTALL-ADMITTED"
    if (ETC.is_symlink() or marker.is_symlink() or not marker.is_file()
            or marker.stat().st_uid or marker.stat().st_mode & 0o022):
        raise RuntimeError("REFUSE_ADMISSION")
    if not ROOT.is_dir() or ROOT.is_symlink() or ROOT.stat().st_uid or not all(active(u) for u in UNITS):
        raise RuntimeError("REFUSE_DEMO_LAYOUT")
    for name in ("tokens.env", "operator.env", "simulator.env"):
        path = ETC / name
        if path.is_symlink() or not path.is_file() or path.stat().st_uid or path.stat().st_mode & 0o007:
            raise RuntimeError("REFUSE_CREDENTIAL_PERMISSIONS")
    if active("ugv-beta1-live.service") or active(TARGET):
        raise RuntimeError("REFUSE_OTHER_PROFILE_ACTIVE")
    if any(existing(p) for p in (PREFIX, SITE, *(UNIT_DIR / u for u in (*SERVICES, TARGET)))):
        raise RuntimeError("REFUSE_DESTINATION_EXISTS")
    for port in (5052, 8766, 8444):
        with socket.socket() as probe:
            try:
                probe.bind(("0.0.0.0", port))
            except OSError:
                raise RuntimeError(f"REFUSE_PORT_BUSY_{port}: stop only the old foreground launcher with Ctrl-C")
    for command in ("nginx", "systemctl"):
        if not shutil.which(command):
            raise RuntimeError(f"REFUSE_MISSING_{command}")
    return protected()


def config(entries, cert, key):
    for path in (cert, key, str(CREDS)):
        if not path or not re.fullmatch(r"/[A-Za-z0-9._/-]+", path) or not Path(path).is_file():
            raise RuntimeError("REFUSE_TLS_OR_AUTH_FILE")
    raw = entries["BETA1-LIVE-READONLY/nginx/ugv-beta1-readonly.conf.example"].decode()
    return raw.replace("/REPLACE/WITH/APPROVED/fullchain.pem", cert).replace(
        "/REPLACE/WITH/APPROVED/privkey.pem", key)


def write_new(path, text):
    with path.open("x", encoding="utf-8") as file:
        file.write(text)


def remove_deployment(backup):
    loaded = [u for u in (TARGET, *SERVICES) if existing(UNIT_DIR / u) or active(u)]
    if loaded:
        system("stop", *loaded)
    if any(active(u) for u in (*SERVICES, TARGET)):
        raise RuntimeError("REFUSE_READONLY_STOP")
    if (UNIT_DIR / "multi-user.target.wants" / TARGET).is_symlink():
        system("disable", TARGET)
    SITE.unlink(missing_ok=True)
    for unit in (*SERVICES, TARGET):
        (UNIT_DIR / unit).unlink(missing_ok=True)
    system("daemon-reload")
    run("nginx", "-t")
    system("reload", "nginx")
    if PREFIX.exists():
        PREFIX.rename(backup / "retired")


def health():
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(25):
        try:
            with client.open("http://127.0.0.1:8766/api/beta1/state", timeout=1) as response:
                state = json.load(response)
            if (state["transport"] == "LIVE_READONLY" and not state["traction_allowed"]
                    and state["deployment"]["commands_blocked"]
                    and all(active(u) for u in SERVICES)):
                return
        except (OSError, ValueError, KeyError):
            pass
        time.sleep(1)
    raise RuntimeError("READONLY_HEALTH_FAILED")


def deploy(entries, site, backup, owner_pid):
    # Old DEMO tree, units, nginx sites and permissions are never overwritten.
    # Refusal of existing destinations makes absence the rollback baseline.
    (backup / "baseline.json").write_text(json.dumps({"owner_pid": owner_pid, "destinations": "absent"}))
    PREFIX.mkdir()
    try:
        extract(entries, PREFIX / "current")
        python = PREFIX / "venv/bin/python"
        run(sys.executable, "-m", "venv", str(PREFIX / "venv"))
        run(str(python), "-m", "pip", "install", "--only-binary=:all:",
            "-r", str(PREFIX / "current/BETA1-LINUX/requirements.txt"), "gunicorn==23.0.0")
        import pwd
        import grp
        user, group = pwd.getpwnam("ugvbeta1"), grp.getgrnam("ugvbeta1")
        if any(p.is_symlink() for p in (DATA, DATA.parent, DATA.parent.parent)):
            raise RuntimeError("REFUSE_DATA_SYMLINK")
        if not DATA.exists():
            DATA.mkdir(mode=0o700, parents=True)
            os.chown(DATA, user.pw_uid, group.gr_gid)
        if not DATA.is_dir() or DATA.stat().st_uid != user.pw_uid:
            raise RuntimeError("REFUSE_DATA_OWNER")
        for unit in (*SERVICES, TARGET):
            write_new(UNIT_DIR / unit, entries["BETA1-LIVE-READONLY/systemd/" + unit].decode())
        write_new(SITE, site)
        run("nginx", "-t")
        system("daemon-reload")
        system("start", TARGET)
        health()
        system("reload", "nginx")
        if protected() != owner_pid or not all(active(u) for u in UNITS):
            raise RuntimeError("BASELINE_CHANGED")
        (PREFIX / "backup").write_text(str(backup))
    except BaseException:
        if any(existing(UNIT_DIR / u) for u in (*SERVICES, TARGET)) or existing(SITE):
            remove_deployment(backup)
        else:
            PREFIX.rename(backup / "retired")
        raise


def main_final():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "upgrade", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    parser.add_argument("--admit", action="store_true")
    parser.add_argument("--cert")
    parser.add_argument("--key")
    args = parser.parse_args(sys.argv[2:])
    entries = payload(Path(sys.argv[1]))
    if args.verify:
        print("PAYLOAD_OK", PAYLOAD_SHA256)
        return
    if args.status:
        for unit in (*UNITS, *SERVICES, TARGET):
            print(unit, "active" if active(unit) else "inactive")
        return
    if args.preflight:
        print("PREFLIGHT_OK owner_pid=" + preflight())
        return
    if os.geteuid() != 0 or not args.admit:
        raise RuntimeError("REFUSE_EXPLICIT_ADMISSION")
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.rollback:
            owner_pid = protected()
            backup = Path((PREFIX / "backup").read_text()).resolve(strict=True)
            if backup.parent != STATE or not (backup / "baseline.json").is_file():
                raise RuntimeError("REFUSE_UNKNOWN_BACKUP")
            remove_deployment(backup)
            if protected() != owner_pid or not all(active(u) for u in UNITS):
                raise RuntimeError("BASELINE_CHANGED")
            print("ROLLBACK_OK", backup)
            return
        site = config(entries, args.cert, args.key)
        owner_pid = preflight()
        STATE.mkdir(mode=0o700, exist_ok=True)
        if STATE.is_symlink() or STATE.stat().st_uid or STATE.stat().st_mode & 0o077:
            raise RuntimeError("REFUSE_BACKUP_DIRECTORY")
        backup = Path(tempfile.mkdtemp(prefix="final-", dir=STATE))
        deploy(entries, site, backup, owner_pid)
        print("UPGRADE_OK", backup)


if __name__ == "__main__":
    def interrupt(_sig, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupt)
    try:
        main_final()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
        print("BLOCKED", type(exc).__name__, exc if isinstance(exc, RuntimeError) else "", file=sys.stderr)
        sys.exit(1)
