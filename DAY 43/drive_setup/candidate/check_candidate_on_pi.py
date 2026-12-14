#!/usr/bin/env python3
import hashlib
import subprocess
from pathlib import Path

p = Path("/tmp/day43-lua-service3/ugv_brake_service3.lua")
data = p.read_bytes()
text = data.decode()
print("sha256", hashlib.sha256(data).hexdigest())
print("bytes", len(data))
print("UGVWEBMAN1", text.count("UGVWEBMAN1"))
print("UGVSTOPC1", text.count("UGVSTOPC1"))
print("service3", "service == 3" in text)
amp = False
for i, line in enumerate(text.splitlines(), 1):
    if "&" in line.split("--", 1)[0]:
        print("AMP_LINE", i, line.strip())
        amp = True
print("amp_code", amp)
subprocess.check_call(["luac5.1", "-p", str(p)])
print("LUAC51_OK")
