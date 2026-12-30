#!/usr/bin/env python3
"""Build the self-contained ugv-beta1-live-control-29.6-install.sh bundle."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "ugv-beta1-live-control-29.6-install.sh"

INCLUDE_DIRS = (
    ROOT / "BETA1-LIVE-CONTROL",
    ROOT / "hmi/beta1-frontend",
    ROOT / "deploy_snapshot_20261116/hmi/web_hmi/beta1",
)
SKIP_PARTS = {"tests", "fixtures", "__pycache__"}
SKIP_NAMES = {"test_live_control.py", "LIVE-CONTROL-ASSUMPTIONS.md"}


def collect_files():
    names = []
    for directory in INCLUDE_DIRS:
        for path in directory.rglob("*"):
            if not path.is_file():
                continue
            if any(part in SKIP_PARTS for part in path.parts):
                continue
            if path.name.startswith("test_") or path.name in SKIP_NAMES:
                continue
            if path.suffix in {".pyc", ".pyo"}:
                continue
            names.append(path.relative_to(ROOT).as_posix())
    profile = "BETA1-OWNER-READONLY/config/profile_physical_markers.json"
    if (ROOT / profile).is_file():
        names.append(profile)
    return sorted(set(names))


def main():
    names = collect_files()
    entries = {}
    for name in names:
        path = ROOT / name
        entries[name] = path.read_bytes().replace(b"\r\n", b"\n")
    blob = json.dumps({p: base64.b64encode(b).decode() for p, b in entries.items()}).encode()
    runtime = (HERE / "ugv-beta1-live-control-29.6-installer.py").read_text(encoding="utf-8")
    runtime = runtime.replace("@DIGEST@", hashlib.sha256(blob).hexdigest()).replace(
        "@PAYLOAD@", base64.b64encode(blob).decode())
    body = "#!/bin/sh\nexec python3 -I - \"$@\" <<'UGV_LIVE_29_6'\n" + runtime + "\nUGV_LIVE_29_6\n"
    OUT.write_bytes(body.encode("utf-8"))
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    (HERE / "INSTALLER-SHA256.txt").write_text(digest + "\n", encoding="ascii")
    print("files", len(names))
    print("installer_sha256", digest)


if __name__ == "__main__":
    main()
