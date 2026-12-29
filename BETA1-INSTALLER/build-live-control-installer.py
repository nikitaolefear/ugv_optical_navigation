import base64
import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
root = here.parent
pin = "07d0a1de1ec0f32eb88d54cf010a8c2d83bdde9f"


def git(*args):
    return subprocess.check_output(["git", "-C", str(root), *args])


prefixes = ("hmi/beta1-frontend/", "deploy_snapshot_20261116/hmi/web_hmi/beta1/")
names = [p for p in git("ls-tree", "-rz", "--name-only", pin).decode().split("\0")
         if p.startswith(prefixes) and "/tests/" not in p and "/fixtures/" not in p]
names.append("BETA1-OWNER-READONLY/config/profile_physical_markers.json")
entries = {p: git("show", pin + ":" + p) for p in names}
for entry in ("BETA1-LIVE-CONTROL/start_backend.py", "BETA1-LIVE-CONTROL/DEPLOY.md"):
    entries[entry] = (root / entry).read_bytes().replace(b"\r\n", b"\n")
blob = json.dumps({p: base64.b64encode(b).decode() for p, b in entries.items()}).encode()
runtime = (here / "live-control-installer-runtime.py").read_text().replace(
    "@DIGEST@", hashlib.sha256(blob).hexdigest()).replace("@PAYLOAD@", base64.b64encode(blob).decode())
out = root / "ugv-beta1-live-control-install.sh"
out.write_bytes(("#!/bin/sh\nexec python3 -I - \"$@\" <<'UGV_CONTROL'\n"
                 + runtime + "\nUGV_CONTROL\n").encode("ascii"))
print(hashlib.sha256(out.read_bytes()).hexdigest())
