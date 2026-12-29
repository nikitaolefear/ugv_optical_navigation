import base64
import hashlib
import json
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
paths = (
    "hmi/beta1-frontend/index.html",
    "hmi/beta1-frontend/static/app.js",
    "deploy_snapshot_20261116/hmi/web_hmi/beta1/controller.py",
    "deploy_snapshot_20261116/hmi/web_hmi/beta1/telemetry_status.py",
)
blob = json.dumps({p: base64.b64encode((root / p).read_bytes().replace(b"\r\n", b"\n")).decode()
                   for p in paths}).encode()
runtime = (here / "power-upgrade-runtime.py").read_text().split("def restart(command):")[0]
runtime = runtime[:runtime.index("def candidate(")] + runtime[runtime.index("def replace("):]
runtime += (here / "power-telemetry-upgrade-runtime.py").read_text()
runtime = runtime.replace("@PAYLOAD@", base64.b64encode(blob).decode())
runtime = runtime.replace("@DIGEST@", hashlib.sha256(blob).hexdigest())
out = root / "ugv-beta1-power-telemetry-upgrade.sh"
out.write_bytes(("#!/bin/sh\nexec python3 -I - \"$@\" <<'UGV_TELEMETRY'\n"
                 + runtime + "\nUGV_TELEMETRY\n").encode("ascii"))
print(hashlib.sha256(out.read_bytes()).hexdigest())
