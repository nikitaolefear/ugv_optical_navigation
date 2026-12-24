"""Embedded runtime for one-file DEMO installer; Python standard library only."""
import argparse
import base64
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import platform
import re
import socket
import subprocess
import sys
import tarfile
import tempfile

PAYLOAD_SHA256 = "__PAYLOAD_SHA256__"
BASE_SHA = "d63a23040b67afbe507ecf47590cda24b78cc5d3"
MANIFEST = "BETA1-LINUX/PACKAGE-SHA256SUMS"
BASE_MANIFEST_SHA256 = "ea1a7918d90a575336c5b3b06a043dfceb62ddf019e58bae675a351f66eb539e"
PREFIXES = ("BETA1-LINUX/", "BETA1-SIMULATOR/", "hmi/beta1-frontend/",
            "deploy_snapshot_20261116/hmi/web_hmi/beta1/")


def fail(message):
    raise SystemExit(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def permitted(name):
    p = PurePosixPath(name)
    return (not p.is_absolute() and p.as_posix() == name and ".." not in p.parts
            and (name == "DEPLOY-RPI5.md" or name.startswith(PREFIXES))
            and not any(part in {".git", ".venv", "__pycache__", "runtime"} for part in p.parts))


def payload(script):
    lines = script.read_text(encoding="ascii").splitlines()
    marks = [i for i, line in enumerate(lines) if line == "# UGV_PAYLOAD_BEGIN"]
    ends = [i for i, line in enumerate(lines) if line == "# UGV_PAYLOAD_END"]
    if len(marks) != 1 or len(ends) != 1 or marks[0] >= ends[0]:
        fail("REFUSE_PAYLOAD_MARKERS")
    try:
        chunks = lines[marks[0]+1:ends[0]]
        if not chunks or any(not x.startswith("# ") for x in chunks):
            fail("REFUSE_PAYLOAD_FORMAT")
        archive = base64.b64decode("".join(x[2:] for x in chunks), validate=True)
    except (ValueError, TypeError):
        fail("REFUSE_PAYLOAD_FORMAT")
    if digest(archive) != PAYLOAD_SHA256:
        fail("REFUSE_PAYLOAD_SHA256")
    entries = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar:
            if (not member.isfile() or not permitted(member.name) or member.name in entries
                    or member.size > 10 * 1024 * 1024):
                fail("REFUSE_ARCHIVE_MEMBER")
            entries[member.name] = tar.extractfile(member).read()
    try:
        if digest(entries[MANIFEST]) != BASE_MANIFEST_SHA256:
            fail("REFUSE_BASE_MANIFEST")
        sums = entries[MANIFEST].decode("utf-8").splitlines()
        expected = {}
        for line in sums:
            sha, name = line.split("  ", 1)
            if not re.fullmatch("[0-9a-f]{64}", sha) or not permitted(name) or name in expected:
                fail("REFUSE_MANIFEST_ENTRY")
            expected[name] = sha
        if MANIFEST in expected or set(entries) != set(expected) | {MANIFEST}:
            fail("REFUSE_MANIFEST_FILE_SET")
        if any(digest(entries[name]) != sha for name, sha in expected.items()):
            fail("REFUSE_FILE_CHECKSUM")
    except (ValueError, KeyError, UnicodeError):
        fail("REFUSE_MANIFEST_FORMAT")
    if "BETA1-LINUX/bin/install.sh" not in expected or "BETA1-LINUX/bin/build-package.py" not in expected:
        fail("REFUSE_INCOMPLETE_PAYLOAD")
    return entries


def extract(entries, root):
    for name, data in sorted(entries.items()):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o755 if name.startswith("BETA1-LINUX/bin/") and name.endswith(".sh") else 0o644)


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def fresh_pi_preflight():
    # No bypass and no changes before explicit installation admission.
    if platform.system() != "Linux" or platform.machine() != "aarch64":
        fail("REFUSE_TARGET: actual install requires Linux ARM64 Raspberry Pi 5")
    model_path = Path("/proc/device-tree/model")
    if not model_path.is_file() or b"Raspberry Pi 5" not in model_path.read_bytes():
        fail("REFUSE_TARGET: Raspberry Pi 5 not identified")
    os_release = Path("/etc/os-release").read_text(encoding="utf-8")
    values = dict(line.split("=", 1) for line in os_release.splitlines() if "=" in line and not line.startswith("#"))
    if (values.get("ID", "").strip('"') not in {"debian", "raspbian"}
            or values.get("VERSION_ID", "").strip('"') != "13"):
        fail("REFUSE_OS: Debian/Raspberry Pi OS 13 required")
    if sys.version_info < (3, 12):
        fail("REFUSE_PYTHON: Python 3.12+ required")
    if os.geteuid() != 0:
        fail("REFUSE_ROOT: approved installation requires administrator privileges")
    if not Path("/run/systemd/system").is_dir():
        fail("REFUSE_SYSTEMD: real service manager not detected")
    etc = Path("/etc/ugv-beta1")
    marker = etc / "CONTROLLED-INSTALL-ADMITTED"
    if (etc.is_symlink() or not marker.is_file() or marker.is_symlink()
            or marker.stat().st_uid != 0 or marker.stat().st_mode & 0o022):
        fail("REFUSE_ADMISSION: separately approved root-owned marker required")
    if {p.name for p in etc.iterdir()} != {marker.name}:
        fail("REFUSE_EXISTING_INSTALL: upgrade/restore requires separate backup procedure")
    paths = ["/opt/ugv-beta1", "/var/lib/ugv-beta1",
             "/etc/nginx/sites-available/ugv-beta1-demo.conf",
             "/etc/nginx/sites-enabled/ugv-beta1-demo.conf"]
    for unit in ("ugv-beta1-backend.service", "ugv-beta1-frontend.service",
                 "ugv-beta1-simulator-owner.service", "ugv-beta1-demo.target"):
        paths.extend(str(Path(directory) / unit) for directory in
                     ("/etc/systemd/system", "/run/systemd/system", "/usr/lib/systemd/system"))
    if any(os.path.lexists(p) for p in paths):
        fail("REFUSE_EXISTING_INSTALL: destination already exists; no overwrite")
    if subprocess.run(["id", "ugvbeta1"], capture_output=True).returncode == 0:
        fail("REFUSE_EXISTING_ACCOUNT: existing DEMO service account")
    for port in (5051, 8765):
        try:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", port))
        except OSError:
            fail(f"REFUSE_PORT_BUSY: {port}")


def install_demo(source, temp):
    fresh_pi_preflight()
    # Download and test pinned Python dependencies before touching UGV destinations.
    # No OS upgrade, existing HMI reload, service start or enable.
    probe = temp / "dependency-probe"
    try:
        run(sys.executable, "-m", "venv", str(probe), stdout=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        run("apt-get", "update")
        run("apt-get", "install", "-y", "python3-venv")
        run(sys.executable, "-m", "venv", str(probe))
    python = probe / "bin/python"
    wheelhouse = temp / "wheels"
    wheelhouse.mkdir()
    requirements = source / "BETA1-LINUX/requirements.txt"
    run(str(python), "-m", "pip", "download", "--only-binary=:all:", "-r", str(requirements), "-d", str(wheelhouse))
    env = dict(os.environ, PIP_NO_INDEX="1", PIP_FIND_LINKS=str(wheelhouse))
    run(str(python), "-m", "pip", "install", "-r", str(requirements), env=env)
    run(str(python), "-c", "import importlib.metadata as m; assert m.version('Flask') == '3.1.3'")
    # Recheck after dependency preparation; install script still enforces its own admission.
    fresh_pi_preflight()
    run("bash", str(source / "BETA1-LINUX/bin/install.sh"), "--apply", env=env)
    print("DEMO_INSTALL_OK: files and units installed; not started or enabled")


def main():
    parser = argparse.ArgumentParser(description="UGV Beta 1.0 portable DEMO installer")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true", help="verify only (default); no installation")
    group.add_argument("--staging", type=Path, metavar="DIR", help="unprivileged trial into new/empty directory")
    group.add_argument("--install-demo", action="store_true", help="fresh approved Raspberry Pi 5 only; no service start")
    args = parser.parse_args(sys.argv[2:])
    entries = payload(Path(sys.argv[1]).resolve())
    print(f"UGV Beta 1.0 DEMO | source {BASE_SHA}")
    print(f"PAYLOAD_OK {len(entries)-1} files, SHA256 {PAYLOAD_SHA256}", flush=True)
    if not args.staging and not args.install_demo:
        print("VERIFY_ONLY: nothing installed; LIVE not supported")
        return
    if args.install_demo:
        fresh_pi_preflight()
    with tempfile.TemporaryDirectory(prefix="ugv-beta1-installer-") as tmp:
        temp = Path(tmp)
        source = temp / "source"
        extract(entries, source)
        if args.staging:
            run("bash", str(source / "BETA1-LINUX/bin/install.sh"), "--staging", str(args.staging))
            print("STAGING_OK: no system services started")
        else:
            install_demo(source, temp)


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        # Do not echo potentially private environment or credentials.
        fail(f"INSTALL_STEP_FAILED: exit={exc.returncode}; do not start services; inspect before retry")
