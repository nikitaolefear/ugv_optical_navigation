#!/usr/bin/env python3
import json
import os
import urllib.request
from pathlib import Path

print("SUDO check skipped here")
hits = []
for root in ("/home/ugvs2", "/var/lib/ugv-day30-4e59f5a", "/opt/ugv-disarm"):
    if not os.path.isdir(root):
        continue
    for dp, dns, fns in os.walk(root):
        for fn in fns:
            low = fn.lower()
            if any(x in low for x in ("mavftp", "ftp_upload", "lua_install", "upload_lua", "script_install")):
                hits.append(os.path.join(dp, fn))
            if fn.endswith(".py") and ("ftp" in low or "lua" in low and "install" in low):
                hits.append(os.path.join(dp, fn))
        if dp.count(os.sep) - root.count(os.sep) > 4:
            dns[:] = [d for d in dns if d not in (".git", "node_modules", "__pycache__", "venv")]
print("HITS", len(hits))
for h in sorted(set(hits))[:40]:
    print(h)

try:
    with urllib.request.urlopen("http://127.0.0.1:8084/api/owner-diagnostics", timeout=5) as r:
        d = json.loads(r.read().decode() or "{}")
    print("STATUSTEXT", [t.get("text") for t in (d.get("statustext") or [])[-10:]])
except Exception as e:
    print("diag", e)

# pymavlink ftp available?
import subprocess
print(
    subprocess.check_output(
        ["/opt/ugv-disarm/venv-owner/bin/python", "-c", "import pymavlink; import pymavlink.mavftp; print('mavftp_ok')"],
        text=True,
        stderr=subprocess.STDOUT,
    )
)
