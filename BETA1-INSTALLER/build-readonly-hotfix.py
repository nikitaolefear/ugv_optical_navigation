"""Build the two-file patch from the installed base and current controller."""
import base64
import hashlib
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
rel = "deploy_snapshot_20261116/hmi/web_hmi/beta1/controller.py"
old = subprocess.check_output(["git", "-C", str(root), "show", "b670866:" + rel])
new = (root / rel).read_bytes().replace(b"\r\n", b"\n")
runtime = Path(__file__).with_name("readonly-hotfix-runtime.py").read_text()
runtime = runtime.replace("@OLD@", hashlib.sha256(old).hexdigest())
runtime = runtime.replace("@NEW@", hashlib.sha256(new).hexdigest())
runtime = runtime.replace("@PAYLOAD@", base64.b64encode(new).decode())
out = root / "ugv-beta1-live-readonly-hotfix.sh"
out.write_bytes(("#!/bin/sh\nexec python3 -I - \"$@\" <<'UGV_HOTFIX'\n"
                 + runtime + "\nUGV_HOTFIX\n").encode("ascii"))
print(hashlib.sha256(out.read_bytes()).hexdigest(), out.name)
