import base64
import hashlib
import json
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
adapter = root / "BETA1-OWNER-READONLY/owner_readonly"
files = (root / "DAY 43/drive_setup/live_owner_conf_read/pixhawk_telemetry.py",
         adapter / "mapper.py", adapter / "power_readback.py")
blob = json.dumps([base64.b64encode(p.read_bytes().replace(b"\r\n", b"\n")).decode()
                   for p in files]).encode()
runtime = (here / "power-owner-integration.py").read_text() + "\n"
runtime += (here / "power-upgrade-runtime.py").read_text().replace(
    "@DIGEST@", hashlib.sha256(blob).hexdigest()).replace("@PAYLOAD@", base64.b64encode(blob).decode())
out = root / "ugv-beta1-physical-power-upgrade.sh"
out.write_bytes(("#!/bin/sh\nexec python3 -I - \"$@\" <<'UGV_POWER'\n"
                 + runtime + "\nUGV_POWER\n").encode("ascii"))
print(hashlib.sha256(out.read_bytes()).hexdigest(), out.name)
