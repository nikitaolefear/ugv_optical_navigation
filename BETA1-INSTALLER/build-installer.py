#!/usr/bin/env python3
"""Build a deterministic single-file shell installer from the tested release."""
import argparse
import base64
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]
BASE_MANIFEST_SHA256 = "ea1a7918d90a575336c5b3b06a043dfceb62ddf019e58bae675a351f66eb539e"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    manifest = ROOT / "BETA1-LINUX/PACKAGE-SHA256SUMS"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != BASE_MANIFEST_SHA256:
        raise SystemExit("REFUSE_BASE_MANIFEST: expected tested DEMO release d63a230")
    with tempfile.TemporaryDirectory(prefix="ugv-installer-build-") as tmp:
        archive = Path(tmp) / "payload.tar.gz"
        subprocess.run([sys.executable, str(ROOT / "BETA1-LINUX/bin/build-package.py"),
                        "--archive", str(archive)], check=True)
        data = archive.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    runtime = (ROOT / "BETA1-INSTALLER/installer-runtime.py").read_text(encoding="ascii")
    assert runtime.count("__PAYLOAD_SHA256__") == 1
    runtime = runtime.replace("__PAYLOAD_SHA256__", sha)
    payload = "\n".join("# " + line for line in textwrap.wrap(base64.b64encode(data).decode("ascii"), 100))
    wrapper = ("#!/bin/sh\nset -eu\n"
               "command -v python3 >/dev/null 2>&1 || { echo 'Python 3 required' >&2; exit 2; }\n"
               "exec python3 - \"$0\" \"$@\" <<'UGV_INSTALLER_PYTHON'\n"
               + runtime + "\nUGV_INSTALLER_PYTHON\n# UGV_PAYLOAD_BEGIN\n"
               + payload + "\n# UGV_PAYLOAD_END\n")
    with args.output.open("x", encoding="ascii", newline="\n") as out:
        out.write(wrapper)
    args.output.chmod(0o755)
    print(f"INSTALLER_BUILT: {args.output.name}; {args.output.stat().st_size} bytes")
    print("SHA256", hashlib.sha256(args.output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
