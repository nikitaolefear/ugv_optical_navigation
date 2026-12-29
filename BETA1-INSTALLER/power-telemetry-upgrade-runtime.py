
ROOT = Path("/opt/ugv-beta1-readonly/current")
BACKUP = STORE / "readonly-power-telemetry"
BACKEND = "ugv-beta1-readonly-backend.service"
OLD = (
    "d3fc725ec1915cb58ee85d8711eada7090bd1868e157b52680333024056b0638",
    "3dc9a3f3b4bab388ec13aad4fe9cddaf56a7f3170f4e1e294f1f740d9d190884",
    "2ee391e197f09e6a6349f2d9ab42362c55e3b6b986e4886f632ceb7c6e517fd5",
    "c1c48c14537bfa2249a25514131cb749e383dfc3276f1520099cf79df5983e0b",
)


def refresh(expected):
    run("systemctl", "restart", BACKEND)
    last = "API not ready"
    for _ in range(30):
        if int(show(OWNER_UNIT, "MainPID")) != expected[0]:
            raise RuntimeError("OWNER_PID_CHANGED")
        try:
            if guard() != expected:
                raise RuntimeError("OWNER_IDENTITY_CHANGED")
            state = get(8766, "beta1/state")
            if (state["transport"] == "LIVE_READONLY" and state["fresh"] is True
                    and state["stop"] is True and state["traction_allowed"] is False
                    and state["deployment"]["commands_blocked"] is True):
                return
            last = "LIVE_READONLY safety or freshness not confirmed"
        except (OSError, KeyError, RuntimeError, subprocess.CalledProcessError) as exc:
            last = str(exc)
        time.sleep(1)
    raise RuntimeError("READONLY_HEALTH_FAILED: " + last)


def swap(new, old, baseline):
    try:
        for path, data in zip(PATHS, new):
            replace(path, data)
        refresh(baseline)
    except BaseException:
        for path, data in zip(PATHS, old):
            replace(path, data)
        if hashes(originals()) != hashes(old):
            raise RuntimeError("ROLLBACK_HASH_MISMATCH")
        print("ROLLBACK_FILES_VERIFIED", flush=True)
        if int(show(OWNER_UNIT, "MainPID")) == baseline[0]:
            refresh(baseline)
            print("ROLLBACK_HEALTH_VERIFIED", flush=True)
        else:
            run("systemctl", "restart", BACKEND)
        raise


def main():
    global PATHS
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    for mode in ("verify", "preflight", "apply", "status", "rollback"):
        modes.add_argument("--" + mode, action="store_true")
    args = parser.parse_args()
    blob = base64.b64decode(PACKED, validate=True)
    if sha(blob) != DIGEST:
        raise RuntimeError("PAYLOAD_HASH_MISMATCH")
    entries = json.loads(blob)
    PATHS = tuple(ROOT / path for path in entries)
    new = tuple(base64.b64decode(data, validate=True) for data in entries.values())
    for path, data in zip(PATHS, new):
        if path.suffix == ".py":
            compile(data, str(path), "exec")
    if args.verify:
        print("PAYLOAD_OK", DIGEST)
        return
    if (os.geteuid() or platform.machine() != "aarch64"
            or b"Raspberry Pi 5" not in Path("/proc/device-tree/model").read_bytes()
            or not re.search(r'(?m)^VERSION_ID="?13"?$', Path("/etc/os-release").read_text())
            or STORE.is_symlink() or STORE.stat().st_uid or STORE.stat().st_mode & 0o077):
        raise RuntimeError("REFUSE_TARGET")
    if args.status:
        print("OWNER_PID", show(OWNER_UNIT, "MainPID"))
        for path, digest in zip(PATHS, hashes(originals())):
            print(digest, path)
        return
    if args.preflight:
        if hashes(originals()) != OLD or shutil.disk_usage(STORE).free < 16 * 1024**2:
            raise RuntimeError("REFUSE_BASE_OR_SPACE")
        print("PREFLIGHT_OK owner_pid=" + str(guard()[0]))
        return
    with (STORE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        baseline = guard()
        current = originals()
        if args.apply:
            if hashes(current) != OLD or shutil.disk_usage(STORE).free < 16 * 1024**2:
                raise RuntimeError("REFUSE_BASE_OR_SPACE")
            BACKUP.mkdir(mode=0o700, exist_ok=True)
            if BACKUP.is_symlink() or BACKUP.stat().st_uid or BACKUP.stat().st_mode & 0o077:
                raise RuntimeError("REFUSE_BACKUP_DIRECTORY")
            if not any(BACKUP.iterdir()):
                for i, data in enumerate(current):
                    with (BACKUP / str(i)).open("xb") as file:
                        file.write(data)
            saved = load_backup()
            swap(new, saved, baseline)
            print("APPLY_OK", baseline[0])
        else:
            saved = load_backup()
            if hashes(current) == OLD:
                print("ROLLBACK_ALREADY_VERIFIED", baseline[0])
                return
            if hashes(current) != hashes(new):
                raise RuntimeError("REFUSE_INSTALLED_HASH")
            swap(saved, current, baseline)
            print("ROLLBACK_OK", baseline[0])


def load_backup():
    if BACKUP.is_symlink() or BACKUP.stat().st_uid or BACKUP.stat().st_mode & 0o077:
        raise RuntimeError("REFUSE_BACKUP_DIRECTORY")
    paths = [BACKUP / str(i) for i in range(len(OLD))]
    if any(p.is_symlink() or not p.is_file() or p.stat().st_uid for p in paths):
        raise RuntimeError("REFUSE_BACKUP_LAYOUT")
    saved = tuple(p.read_bytes() for p in paths)
    if hashes(saved) != OLD:
        raise RuntimeError("REFUSE_BACKUP_HASH")
    return saved


if __name__ == "__main__":
    main()
