import base64
import hashlib
import json
from pathlib import Path
import subprocess

here = Path(__file__).resolve().parent
root = here.parent
pin = "07d0a1de1ec0f32eb88d54cf010a8c2d83bdde9f"
base = "724584688358ed1d69d7d68e9c4f9c924ba7a35d"
backend = "BETA1-LIVE-CONTROL/start_backend.py"
files = [backend, *("hmi/beta1-frontend/" + name for name in
                   ("serve.py", "static/adapter.js", "static/app.js", "static/profile.js"))]
entries = {}
for name in files:
    before = subprocess.check_output(
        ["git", "show", f"{base if name == backend else pin}:{name}"], cwd=root)
    after = (root / name).read_bytes().replace(b"\r\n", b"\n")
    entries[name] = [base64.b64encode(value).decode() for value in (before, after)]
blob = json.dumps(entries, sort_keys=True).encode()
runtime = (here / "live-control-hotfix-runtime.py").read_text(encoding="utf-8")
runtime = runtime.replace("@PAYLOAD@", base64.b64encode(blob).decode())
runtime = runtime.replace("@DIGEST@", hashlib.sha256(blob).hexdigest())
out = root / "ugv-beta1-live-control-hotfix.sh"
out.write_bytes(("#!/bin/sh\nexec python3 -I - \"$@\" <<'UGV_HOTFIX'\n"
                 + runtime + "\nUGV_HOTFIX\n").encode("utf-8"))
print(hashlib.sha256(out.read_bytes()).hexdigest())
