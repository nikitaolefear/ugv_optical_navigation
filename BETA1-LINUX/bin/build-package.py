#!/usr/bin/env python3
"""Build or stage a checksum-locked DEMO payload; never starts services."""
import argparse
import gzip
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import tarfile

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "BETA1-LINUX/PACKAGE-SHA256SUMS"
PREFIXES = ("BETA1-LINUX/", "BETA1-SIMULATOR/", "hmi/beta1-frontend/",
            "deploy_snapshot_20261116/hmi/web_hmi/beta1/")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_payload():
    manifest = ROOT / MANIFEST
    entries = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        checksum, name = line.split("  ", 1)
        path = PurePosixPath(name)
        if (not re.fullmatch(r"[0-9a-f]{64}", checksum) or path.is_absolute()
                or path.as_posix() != name or ".." in path.parts or name in entries
                or name == MANIFEST
                or not (name == "DEPLOY-RPI5.md" or name.startswith(PREFIXES))
                or any(p in {"runtime", ".venv", "__pycache__", ".git"} for p in path.parts)):
            raise SystemExit("INVALID_MANIFEST_ENTRY: " + name)
        src = ROOT / name
        if not src.is_file() or src.is_symlink() or src.resolve() != src:
            raise SystemExit("MISSING_OR_UNSAFE_FILE: " + name)
        data = src.read_bytes()
        if digest(data) != checksum:
            raise SystemExit("CHECKSUM_MISMATCH: " + name)
        entries[name] = data
    if not entries or "BETA1-LINUX/bin/install.sh" not in entries:
        raise SystemExit("EMPTY_OR_INCOMPLETE_MANIFEST")
    entries[MANIFEST] = manifest.read_bytes()
    return entries


def mode(name):
    return 0o755 if name.startswith("BETA1-LINUX/bin/") and name.endswith(".sh") else 0o644


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--verify", action="store_true")
    group.add_argument("--directory", type=Path, help="copy into a new or empty staging directory")
    group.add_argument("--archive", type=Path, help="create a deterministic .tar.gz, must not exist")
    args = parser.parse_args()
    entries = read_payload()
    if args.directory:
        target = args.directory
        if target.exists() and (not target.is_dir() or any(target.iterdir())):
            raise SystemExit("STAGING_NOT_EMPTY")
        target.mkdir(parents=True, exist_ok=True)
        for name, data in sorted(entries.items()):
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            dest.chmod(mode(name))
    elif args.archive:
        with args.archive.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
            with tarfile.open(fileobj=gz, mode="w") as tar:
                for name, data in sorted(entries.items()):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    info.mode = mode(name)
                    info.mtime = 0
                    tar.addfile(info, io.BytesIO(data))
    print(f"PACKAGE_VERIFIED {len(entries)-1} files, manifest included, DEMO only")


if __name__ == "__main__":
    main()
