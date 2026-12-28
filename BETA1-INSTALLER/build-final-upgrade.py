"""Rebuild the final one-file installer from the accepted integration tree."""
import base64
import gzip
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import textwrap

HERE = Path(__file__).resolve().parent
BASE = "b6708662b4a46feaf8f2a3655f238a9cba43871d"
MANIFEST = "BETA1-LINUX/PACKAGE-SHA256SUMS"


def git(*args):
    return subprocess.check_output(["git", "-C", str(HERE.parent), *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    prefixes = ("BETA1-LINUX/", "BETA1-OWNER-READONLY/", "BETA1-LIVE-READONLY/",
                "hmi/beta1-frontend/", "deploy_snapshot_20261116/hmi/web_hmi/beta1/")
    entries = {name: git("show", BASE + ":" + name)
               for name in git("ls-tree", "-rz", "--name-only", BASE).decode().split("\0")
               if name.startswith(prefixes) and name != MANIFEST}
    entries[MANIFEST] = "".join(f"{sha(data)}  {name}\n"
                                for name, data in sorted(entries.items())).encode()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            for name, data in sorted(entries.items()):
                entry = tarfile.TarInfo(name)
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
    payload = buf.getvalue()
    runtime = (HERE / "installer-runtime.py").read_text().split("def fresh_pi_preflight")[0]
    runtime = runtime.replace("__PAYLOAD_SHA256__", sha(payload))
    runtime = runtime.replace("ea1a7918d90a575336c5b3b06a043dfceb62ddf019e58bae675a351f66eb539e",
                              sha(entries[MANIFEST]))
    runtime = runtime.replace('PREFIXES = (', 'PREFIXES = ("BETA1-LIVE-READONLY/", "BETA1-OWNER-READONLY/", ')
    old = git("show", "484c9cff21b141241ebc5b604fe9e6edfc125785:BETA1-INSTALLER/upgrade-runtime.py").decode()
    runtime += old.split("def preflight():")[0]
    runtime += (HERE / "final-upgrade-runtime.py").read_text(encoding="ascii")
    out = HERE.parent / "ugv-beta1-live-readonly-final-upgrade.sh"
    out.write_bytes(("#!/bin/sh\nset -eu\nexec python3 -I - \"$0\" \"$@\" <<'UGV_UPGRADE'\n"
                     + runtime + "\nUGV_UPGRADE\n# UGV_PAYLOAD_BEGIN\n"
                     + "\n".join("# " + line for line in textwrap.wrap(base64.b64encode(payload).decode(), 100))
                     + "\n# UGV_PAYLOAD_END\n").encode("ascii"))
    print(sha(out.read_bytes()), out.name)


if __name__ == "__main__":
    main()
