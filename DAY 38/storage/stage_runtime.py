"""Verify and stage an approved sealed C/D ZIP; never extract or install it."""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile

MIB = 1024 * 1024
TARGET_MOUNTS = (Path("/opt/ugv-disarm/package"), Path("/var/lib/ugv-day30-4e59f5a/payload"))


def archive_bytes(path):
    with zipfile.ZipFile(path) as archive:
        files = {}
        for entry in archive.infolist():
            name = entry.filename
            pure = PurePosixPath(name)
            if (pure.is_absolute() or "\\" in name or ".." in pure.parts
                or any(part in {".git", ".vscode-server", ".codex"} for part in pure.parts)
                or name in files or ((entry.external_attr >> 16) & 0o170000) == 0o120000):
                raise ValueError(f"Unexpected ZIP member: {name!r}")
            files[name] = entry
        required = {"bundle.py", "manifest.json", "SHA256SUMS"}
        if not required.issubset(files) or not any(name.startswith("candidate/") for name in files):
            raise ValueError("Expected a sealed C/D bundle with installer, manifest and checksums")
        return sum(entry.file_size for entry in files.values())


def capacity(inbox, required, targets=TARGET_MOUNTS):
    # Apply the full headroom on every involved filesystem, including separate mounts.
    for directory in (inbox, *targets):
        if not directory.is_dir() or directory.is_symlink():
            raise ValueError(f"Expected an existing directory: {directory}")
        free = shutil.disk_usage(directory).free
        if free < required:
            raise ValueError(f"Insufficient space on {directory}: {free} bytes available; need {required}")


def receive(stream, inbox, filename, size, expected, required, targets=TARGET_MOUNTS):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.zip", filename):
        raise ValueError("Invalid package filename")
    capacity(inbox, required, targets)
    folder = Path(tempfile.mkdtemp(prefix="delivery-", dir=inbox))
    partial = folder / f"{filename}.partial"
    with partial.open("xb") as output:
        remaining = size
        digest = hashlib.sha256()
        while remaining:
            block = stream.read(min(MIB, remaining))
            if not block:
                raise ValueError(f"Short upload; incomplete file retained at {partial}")
            output.write(block)
            digest.update(block)
            remaining -= len(block)
        if stream.read(1) or digest.hexdigest() != expected:
            raise ValueError(f"Upload length or SHA256 mismatch; incomplete file retained at {partial}")
        output.flush()
        os.fsync(output.fileno())
    final = folder / filename
    partial.rename(final)
    with final.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Staged file readback failed: {final}")
    print(f"STAGED {final} SHA256={expected} bytes={size}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("check", "upload", "_receive"))
    parser.add_argument("package")
    parser.add_argument("size", type=int)
    parser.add_argument("sha256")
    parser.add_argument("--host", help="OpenSSH user@host; required for upload")
    parser.add_argument("--reserve-mib", type=int, default=2048)
    parser.add_argument("--rollback-mib", type=int)
    args = parser.parse_args()
    expected = args.sha256.lower()
    if not re.fullmatch("[0-9a-f]{64}", expected) or args.size <= 0:
        parser.error("expected a positive size and a 64-hex SHA256")
    if args.operation == "_receive":
        receive(sys.stdin.buffer, Path.home() / ".ugv-incoming",
                args.package, args.size, expected, args.reserve_mib * MIB)
        return
    package = Path(args.package)
    with package.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size != args.size or hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Local size or SHA256 differs from the approved values")
        expanded = archive_bytes(package)
        print(f"PASS: approved ZIP size and SHA256; expanded bytes={expanded}", flush=True)
        if args.operation == "check":
            return
        if not args.host or not re.fullmatch(r"[A-Za-z0-9_.-]+@[A-Za-z0-9][A-Za-z0-9.-]*", args.host):
            parser.error("upload requires a valid --host user@hostname")
        if args.reserve_mib < 1 or args.rollback_mib is None or args.rollback_mib < 1:
            parser.error("upload requires a positive reserve and an explicit rollback budget")
        needed = args.size + expanded + (args.reserve_mib + args.rollback_mib) * MIB
        quota = (needed + MIB - 1) // MIB
        remote = shlex.join(["python3", "-B", "-c", Path(__file__).read_text(encoding="utf-8"),
                             "_receive", package.name, str(args.size), expected, "--reserve-mib", str(quota)])
        stream.seek(0)
        subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                        "-o", "UpdateHostKeys=no", "-o", "ConnectTimeout=8", args.host, remote],
                       stdin=stream, check=True)


if __name__ == "__main__":
    main()
