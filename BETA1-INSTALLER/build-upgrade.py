"""Build the self-contained upgrade from the pinned integration commit."""
import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import textwrap

BASE = "a212307d89899a768a2864708e29abf95df47c08"
MANIFEST = "BETA1-LINUX/PACKAGE-SHA256SUMS"
HERE = Path(__file__).resolve().parent


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE.parent), *args])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    names = git("ls-tree", "-rz", "--name-only", BASE).decode().split("\0")
    entries = {}
    for name in names:
        if name == MANIFEST:
            continue
        if name == "DEPLOY-RPI5.md" or name.startswith((
                "BETA1-LINUX/", "BETA1-SIMULATOR/", "BETA1-LIVE-READONLY/",
                "BETA1-OWNER-READONLY/", "hmi/beta1-frontend/",
                "deploy_snapshot_20261116/hmi/web_hmi/beta1/")):
            entries[name] = git("show", BASE + ":" + name)
    entries["BETA1-LINUX/bin/start-live-readonly-isolated.sh"] = (
        HERE / "start-live-readonly-isolated.sh").read_bytes()
    manifest = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(entries.items())).encode()
    entries[MANIFEST] = manifest
    raw = io.BytesIO()
    with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as tar:
            for name, data in sorted(entries.items()):
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
    payload = raw.getvalue()
    runtime = (HERE / "installer-runtime.py").read_text(encoding="ascii").split("def fresh_pi_preflight")[0]
    runtime = runtime.replace("__PAYLOAD_SHA256__", digest(payload))
    runtime = runtime.replace("ea1a7918d90a575336c5b3b06a043dfceb62ddf019e58bae675a351f66eb539e", digest(manifest))
    runtime = runtime.replace('PREFIXES = (', 'PREFIXES = ("BETA1-LIVE-READONLY/", "BETA1-OWNER-READONLY/", ')
    runtime += (HERE / "upgrade-runtime.py").read_text(encoding="ascii")
    wrapper = ("#!/bin/sh\nset -eu\nexec python3 -I - \"$0\" \"$@\" <<'UGV_UPGRADE'\n"
               + runtime + "\nUGV_UPGRADE\n# UGV_PAYLOAD_BEGIN\n"
               + "\n".join("# "+line for line in textwrap.wrap(base64.b64encode(payload).decode(), 100))
               + "\n# UGV_PAYLOAD_END\n")
    out = HERE.parent / "ugv-beta1-live-readonly-upgrade.sh"
    out.write_bytes(wrapper.encode("ascii"))
    print(digest(out.read_bytes()), out.name)


if __name__ == "__main__":
    main()
