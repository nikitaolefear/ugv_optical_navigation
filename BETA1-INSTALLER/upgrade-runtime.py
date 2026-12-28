"""Upgrade only the installed Beta tree."""
import shutil
import time

UNITS = ("ugv-beta1-demo.target", "ugv-beta1-frontend.service",
         "ugv-beta1-simulator-owner.service", "ugv-beta1-backend.service")
ROOT = Path("/opt/ugv-beta1")
STATE = Path("/opt/.ugv-beta1-upgrade")
ETC = Path("/etc/ugv-beta1")


def system(*args):
    run("systemctl", *args)


def active(unit):
    return subprocess.run(["systemctl", "is-active", "--quiet", unit]).returncode == 0


def protected():
    from urllib.request import build_opener, ProxyHandler
    opener = build_opener(ProxyHandler({}))
    def get(url):
        with opener.open("http://127.0.0.1:" + url, timeout=3) as response:
            return __import__("json").load(response)
    command = subprocess.check_output(
        ["systemctl", "show", "ugv-hmi", "-p", "ExecStart", "--value"], text=True)
    inhibit = Path("/run/ugv-disarm-policy/inhibit")
    if (not active("ugv-hmi") or "current-hold-only" not in command
            or "--brake-hold-only" not in command or "--externalnav-observe-only" not in command
            or any(flag in command for flag in ("--web-arm-boot-id", "--externalnav-tx", "--first-motion-traction"))
            or inhibit.is_symlink() or not inhibit.is_file() or inhibit.stat().st_uid != 0
            or inhibit.stat().st_mode & 0o222):
        raise RuntimeError("REFUSE_OWNER_PROFILE")
    stop = get("8084/api/production-stop")
    arm = get("8082/api/telemetry").get("armed", {})
    if (stop.get("stop_latch") is not True or stop.get("movement_allowed") is not False
            or arm.get("state") != "FRESH" or arm.get("value") != "DISARMED"):
        raise RuntimeError("REFUSE_OWNER_STATE")
    return subprocess.check_output(
        ["systemctl", "show", "ugv-hmi", "-p", "MainPID", "--value"], text=True).strip()


def preflight():
    if (os.geteuid() != 0 or platform.machine() != "aarch64"
            or b"Raspberry Pi 5" not in Path("/proc/device-tree/model").read_bytes()
            or not re.search(r'(?m)^VERSION_ID="?13"?$', Path("/etc/os-release").read_text())
            or sys.version_info < (3, 12)):
        raise RuntimeError("REFUSE_TARGET")
    marker = ETC / "CONTROLLED-INSTALL-ADMITTED"
    if (ETC.is_symlink() or marker.is_symlink() or not marker.is_file()
            or marker.stat().st_uid or marker.stat().st_mode & 0o022):
        raise RuntimeError("REFUSE_ADMISSION")
    if (ROOT.is_symlink() or not ROOT.is_dir() or ROOT.stat().st_uid or not (ETC / "demo.env").is_file()
            or not (ETC / "tokens.env").is_file()):
        raise RuntimeError("REFUSE_EXISTING_INSTALL")
    if active("ugv-beta1-live-readonly.target") or active("ugv-beta1-live.service"):
        raise RuntimeError("REFUSE_OTHER_PROFILE_ACTIVE")
    for port in (5052, 8766):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                raise RuntimeError("REFUSE_READONLY_PORT_BUSY")
    for unit in UNITS:
        path = subprocess.check_output(
            ["systemctl", "show", unit, "-p", "FragmentPath", "--value"], text=True).strip()
        if path != "/etc/systemd/system/" + unit:
            raise RuntimeError("REFUSE_UNIT_LAYOUT")
    return protected()


def stop_beta():
    system("stop", *UNITS)
    if any(active(unit) for unit in UNITS):
        raise RuntimeError("REFUSE_BETA_STOP")


def restore_services(running):
    if running:
        system("start", *running)
    if "ugv-beta1-demo.target" in running:
        for _ in range(25):
            probe = subprocess.run(["curl", "-fsS", "--max-time", "1",
                                    "http://127.0.0.1:8765/api/beta1/state"], stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
            if probe.returncode == 0 and all(active(unit) for unit in UNITS):
                return
            time.sleep(1)
        raise RuntimeError("BETA_HEALTH_FAILED")


def transaction(candidate, backup, owner_pid, dependencies=None):
    running = tuple(unit for unit in UNITS if active(unit))
    try:
        stop_beta()
        ROOT.rename(backup)
        print("BACKUP", backup, flush=True)
        candidate.rename(ROOT)
        if dependencies:
            dependencies()
        restore_services(running)
        if protected() != owner_pid:
            raise RuntimeError("OWNER_PID_CHANGED")
    except BaseException:
        if backup.exists():
            stop_beta()
            if ROOT.exists():
                ROOT.rename(candidate)
            backup.rename(ROOT)
        restore_services(running)
        print("BETA_RESTORED", flush=True)
        raise


def upgrade(entries, owner_pid):
    work = Path(tempfile.mkdtemp(prefix="release-", dir=STATE))
    candidate, backup = work / "candidate", work / "previous"
    staged = work / "payload"
    extract(entries, staged)
    # Preserve installed auxiliary files. Runtime, settings and tokens use /var/lib and /etc.
    shutil.copytree(ROOT, candidate, symlinks=True)
    for name in entries:
        target = candidate / name
        for parent in (target, *target.parents):
            if parent == candidate:
                break
            if parent.is_symlink():
                raise RuntimeError("REFUSE_INSTALL_SYMLINK")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(staged / name, target)
    wheels = work / "wheels"
    probe = work / "dependency-probe"
    run(sys.executable, "-m", "venv", str(probe))
    run(str(probe / "bin/python"), "-m", "pip", "download", "--only-binary=:all:",
        "-r", str(staged / "BETA1-LINUX/requirements.txt"), "-d", str(wheels))

    def dependencies():
        venv = ROOT / "BETA1-LINUX/.venv"
        if venv.exists():
            shutil.rmtree(venv)
        run(sys.executable, "-m", "venv", str(venv))
        run(str(venv / "bin/python"), "-m", "pip", "install", "--no-index", "--find-links",
            str(wheels), "-r", str(ROOT / "BETA1-LINUX/requirements.txt"))

    if preflight() != owner_pid:
        raise RuntimeError("OWNER_PID_CHANGED")
    transaction(candidate, backup, owner_pid, dependencies)
    print("UPGRADE_OK", backup)


def main_upgrade():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "upgrade", "status"):
        modes.add_argument("--" + mode, action="store_true")
    modes.add_argument("--rollback", metavar="BACKUP")
    args = parser.parse_args(sys.argv[2:])
    entries = payload(Path(sys.argv[1]))
    if args.verify:
        print("PAYLOAD_OK", len(entries)-1, PAYLOAD_SHA256)
        return
    if args.status:
        for unit in UNITS:
            print(unit, "active" if active(unit) else "inactive")
        if STATE.is_dir():
            for backup in sorted(STATE.glob("release-*/previous")):
                print("BACKUP", backup)
        return
    pid = preflight()
    if args.preflight:
        print("PREFLIGHT_OK owner_pid=" + pid)
        return
    STATE.mkdir(mode=0o700, exist_ok=True)
    if STATE.is_symlink() or STATE.stat().st_uid or STATE.stat().st_mode & 0o077:
        raise RuntimeError("REFUSE_BACKUP_DIRECTORY")
    import fcntl
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pid = preflight()
        if args.rollback:
            saved = Path(args.rollback).resolve(strict=True)
            if saved not in STATE.glob("release-*/previous") or not saved.is_dir():
                raise RuntimeError("REFUSE_ROLLBACK_PATH")
            work = Path(tempfile.mkdtemp(prefix="release-", dir=STATE))
            transaction(saved, work / "previous", pid)
            print("ROLLBACK_OK", work / "previous")
        else:
            upgrade(entries, pid)


if __name__ == "__main__":
    try:
        main_upgrade()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        print("BLOCKED", type(exc).__name__, exc if isinstance(exc, RuntimeError) else "", file=sys.stderr)
        sys.exit(1)
