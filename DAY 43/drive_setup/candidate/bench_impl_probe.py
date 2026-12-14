#!/usr/bin/env python3
import os
import subprocess

print("SUDO", subprocess.call(["sudo", "-n", "true"]))
print("BOOT", open("/proc/sys/kernel/random/boot_id").read().strip())
pid = None
for line in subprocess.check_output(["pgrep", "-af", "stop_latch_test.hold_runner"], text=True).splitlines():
    if "hold_runner" in line and "bash" not in line:
        print("OWNER", line[:500])
        pid = int(line.split()[0])
if pid:
    print("CWD", os.readlink(f"/proc/{pid}/cwd"))
    env = open(f"/proc/{pid}/environ", "rb").read().split(b"\0")
    for e in env:
        if e.startswith(b"PYTHONPATH=") or e.startswith(b"PWD="):
            print(e.decode())

# locate render script anywhere
for root, dirs, files in os.walk("/usr/local"):
    for f in files:
        if "render_ugv" in f or "hmi_bind" in f:
            print("FOUND", os.path.join(root, f))
for root, dirs, files in os.walk("/opt"):
    for f in files:
        if "render_ugv" in f:
            print("FOUND", os.path.join(root, f))

# owner backend server registration for brake ops
hr = "/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py"
txt = open(hr, errors="ignore").read()
for key in ["BRAKE_OPERATIONS", "OwnerServer", "command_long", "param_set", "web_brake", "mavlink"]:
    print(key, txt.count(key))

# check auth login mechanism / default users?
for p in [
    "/var/lib/ugv-pixhawk",
    "/var/lib/ugv-hmi",
    "/home/ugvs2/.local/state/ugv-hmi",
]:
    if os.path.isdir(p):
        print("DIR", p, os.listdir(p)[:30])
