# D6.5 offline Linux acceptance

The sealed installer is `DAY 37/stage-d64/bundle/bundle.py`. Do not edit it. Do not copy the private baseline into git. Do not use the Raspberry Pi, Pixhawk, serial, camera, or actuators.

The procedure below was executed on 08.12.2026 in Ubuntu 24.04.5 under WSL2. The result is `DAY 37/STAGE-D65-OFFLINE-ACCEPTANCE-FINAL.md`. Destinations are the installer `live()` paths: the owner root is `/var/lib/ugv-day30-4e59f5a/payload`, so `owner/disarm_control/ipc.py` lands at `payload/disarm_control/ipc.py`.

## Windows commands for the operator

Run these in an elevated PowerShell only after a separate confirmation. They can require a laptop reboot. Do not run them from an unelevated session.

Read the current feature state first:

```powershell
Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Windows-Subsystem-Linux | Select-Object FeatureName, State
Get-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform | Select-Object FeatureName, State
Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform | Select-Object FeatureName, State
```

Install WSL2 without attaching hardware:

```powershell
wsl --install --no-distribution
wsl --set-default-version 2
```

If Windows asks for a reboot, stop. Reboot only as the operator. After the reboot:

```powershell
wsl --install -d Ubuntu-24.04
wsl --status
wsl --version
wsl --list --verbose
```

`wsl --list --verbose` must show VERSION 2. If WSL reports that firmware virtualization is disabled, stop. Lenovo 83JE BIOS VT-x is then the blocker. The current WMI flag `VirtualizationFirmwareEnabled=False` is not by itself that proof: a hypervisor is already running.

Inside Ubuntu, enable systemd and do not start the rover units:

```bash
sudo tee /etc/wsl.conf >/dev/null <<'EOF'
[boot]
systemd=true
EOF
```

From Windows, after that file exists:

```powershell
wsl --shutdown
wsl -d Ubuntu-24.04
```

`wsl --shutdown` stops the distro. It is not a laptop reboot.

Confirm systemd:

```bash
ps -p 1 -o comm=
systemctl --version
```

The first command must print `systemd`.

## Isolated tree

Run the Linux blocks as root in one shell. `WORK` stays set for the later checks.

Use only these local inputs:

- Private baseline: `/mnt/c/Users/user/Documents/UGV-Day36-secure-20261207/pi-baseline`
- Staged Stage B tree from the D6.3 offline stage: `/mnt/c/Users/user/UGV-Day30/d63-isolated/stage-b-payload/candidate`
- Sealed package: `/mnt/c/Users/user/UGV-Day30/wt/DAY 37/stage-d64/ugv-stage-cd-d64.zip`

The zip must be 120569 bytes and `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.

Do not pass USB into WSL. Do not create `/dev/serial` or `/dev/video`. Do not copy Pixhawk Lua onto a flight controller. The three units below are stubs with `ExecStart=/bin/true`. Leave them disabled and stopped.

```bash
set -euo pipefail
ZIP=/mnt/c/Users/user/UGV-Day30/wt/DAY\ 37/stage-d64/ugv-stage-cd-d64.zip
BASE=/mnt/c/Users/user/Documents/UGV-Day36-secure-20261207/pi-baseline
STAGED=/mnt/c/Users/user/UGV-Day30/d63-isolated/stage-b-payload/candidate
export WORK=/var/tmp/ugv-d65
rm -rf "$WORK"
mkdir -p "$WORK"
cp "$ZIP" "$WORK/ugv-stage-cd-d64.zip"
echo "3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc  $WORK/ugv-stage-cd-d64.zip" | sha256sum -c --strict
unzip -q "$WORK/ugv-stage-cd-d64.zip" -d "$WORK/bundle"
( cd "$WORK/bundle" && sha256sum -c --strict SHA256SUMS )

install -d /opt/ugv-disarm/package /var/lib/ugv-day30-4e59f5a/payload
install -d /usr/local/libexec/ugv /etc/systemd/system/ugv-hmi.service.d /run/ugv-disarm-policy
: > /run/ugv-disarm-policy/inhibit

copy_staged() {
  install -D "$STAGED/$1" "$2"
}
copy_base() {
  install -D "$BASE/$1" "$2"
}

copy_base frontend/auth/web_hmi/app.py /opt/ugv-disarm/package/auth/web_hmi/app.py
copy_staged frontend/auth/web_hmi/templates/index.html /opt/ugv-disarm/package/auth/web_hmi/templates/index.html
copy_staged frontend/auth/web_hmi/static/brakes.js /opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
copy_staged frontend/auth/web_hmi/telemetry_bridge.py /opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py
copy_base frontend/disarm_control/gateway.py /opt/ugv-disarm/package/disarm_control/gateway.py
copy_base frontend/disarm_control/ipc.py /opt/ugv-disarm/package/disarm_control/ipc.py

copy_staged owner/owner/stop_latch_test/hold_runner.py /var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py
copy_staged owner/disarm_control/ipc.py /var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py
copy_staged owner/owner/web_hmi/fc_boot_guard.py /var/lib/ugv-day30-4e59f5a/payload/owner/web_hmi/fc_boot_guard.py
copy_staged owner/owner/web_hmi/pixhawk_telemetry.py /var/lib/ugv-day30-4e59f5a/payload/owner/web_hmi/pixhawk_telemetry.py
copy_staged owner/production_stop/control_authority.py /var/lib/ugv-day30-4e59f5a/payload/production_stop/control_authority.py
copy_staged owner/production_stop/owner_bridge.py /var/lib/ugv-day30-4e59f5a/payload/production_stop/owner_bridge.py
copy_staged owner/production_stop/web_manual_link.py /var/lib/ugv-day30-4e59f5a/payload/production_stop/web_manual_link.py
copy_base owner/production_stop/brake_link.py /var/lib/ugv-day30-4e59f5a/payload/production_stop/brake_link.py
copy_base owner/production_stop/bench_brake_link.py /var/lib/ugv-day30-4e59f5a/payload/production_stop/bench_brake_link.py

install -m 0644 "$WORK/bundle/recovery/start_hold_only.py" /usr/local/libexec/ugv/start_hold_only.py
install -m 0644 "$WORK/bundle/recovery/zzzz-day30-4e59f5a.conf" /etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf

for unit in ugv-hmi-auth ugv-command-gateway ugv-hmi; do
  cat > "/etc/systemd/system/${unit}.service" <<'EOF'
[Unit]
Description=Isolated UGV acceptance stub. No hardware.
[Service]
Type=oneshot
ExecStart=/bin/true
EOF
  systemctl disable --now "$unit" || true
done
systemctl daemon-reload
for unit in ugv-hmi-auth ugv-command-gateway ugv-hmi; do
  test "$(systemctl show "$unit" -p ActiveState --value)" = inactive
done
```

The 23 paths that the package adds must be absent before install. `bundle.py` lists them as `None` in `TARGETS`.

Check the prepared digests before any install:

```bash
cd "$WORK/bundle"
python3 - <<'PY'
import hashlib, pathlib, bundle
for name, expected in (bundle.TARGETS | bundle.DEPENDENCIES).items():
    path = bundle.live(name)
    data = path.read_bytes() if path.is_file() else None
    actual = None if data is None else hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f"prep mismatch {name}: {actual}")
print("prep-pins-ok", len(bundle.TARGETS | bundle.DEPENDENCIES))
PY
```

`prep-pins-ok` must be 38. Stop if it is not.

## Acceptance sequence

Run as root from `$WORK/bundle`. Keep `/run/ugv-disarm-policy/inhibit` in place except where a step says otherwise. Do not start the three units.

Wrong baseline, before any successful install:

```bash
cp -a /opt/ugv-disarm/package/auth/web_hmi/app.py /var/tmp/app.py.stageb
printf x >> /opt/ugv-disarm/package/auth/web_hmi/app.py
set +e
python3 bundle.py install .
code=$?
set -e
test "$code" -ne 0
cp -a /var/tmp/app.py.stageb /opt/ugv-disarm/package/auth/web_hmi/app.py
```

The installer must exit before replacing a file. The 23 added paths must still be absent.

Damaged payload, using a copy. Leave the sealed zip unchanged:

```bash
rm -rf /var/tmp/cd-bad
cp -a "$WORK/bundle" /var/tmp/cd-bad
printf x >> /var/tmp/cd-bad/candidate/frontend/auth/web_hmi/app.py
set +e
python3 /var/tmp/cd-bad/bundle.py install /var/tmp/cd-bad
code=$?
set -e
test "$code" -ne 0
```

`sha256sum -c --strict` inside `apply()` must fail. The live tree must still match the Stage B pins.

Install the sealed bundle:

```bash
python3 bundle.py install .
python3 - <<'PY'
import hashlib, bundle
for name, expected in bundle.TARGETS.items():
    manifest = __import__("json").loads(open("manifest.json", encoding="utf-8").read())
    actual = hashlib.sha256(bundle.live(name).read_bytes()).hexdigest()
    if actual != manifest["candidate"][name]:
        raise SystemExit(f"target mismatch {name}")
print("targets-ok", len(bundle.TARGETS))
PY
```

`targets-ok` must be 26.

Runtime import, without starting a mission:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import sys
sys.path.insert(0, "/opt/ugv-disarm/package/DAY 36/stage-d4")
import hmi_mission
from linear_controller import VESC_DUTY_LIMIT
assert VESC_DUTY_LIMIT == 0.02
assert "yaw" in hmi_mission.REJECTED_BODY
sys.path.insert(0, "/var/lib/ugv-day30-4e59f5a/payload/DAY 37/stage-d63")
from mission_owner_hook import attach_existing_owner_runtime
class Owner:
    def __init__(self):
        self.stop_latch = False
        self.movement_allowed = False
        self.mission_backend = None
    def inhibit_blocked(self):
        return True
class Tel:
    state = "READING"
    messages = {}
    started = 0
runtime = attach_existing_owner_runtime(Owner(), Tel(), type("O", (), {
    "snapshot": lambda self: {"tx_enabled": False, "sent": 0, "pose_fresh": False, "reason": "NO_CURRENT_VALID_POSE"},
    "route_pose": lambda self: None,
})())
assert runtime.cycles == 0
assert runtime.mission.real_output_enabled is False
assert runtime.mission.backend.state.value == "inactive"
assert type(runtime.mission.backend.sink).__name__ == "MockMotionSink"
assert type(runtime.mission.backend.brakes).__name__ == "MockBrakeSink"
print("imports-ok")
PY
```

Rollback:

```bash
python3 bundle.py rollback .
python3 - <<'PY'
import hashlib, bundle
pins = {
    "frontend/auth/web_hmi/app.py": "7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b",
    "frontend/auth/web_hmi/templates/index.html": "84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da",
    "owner/owner/stop_latch_test/hold_runner.py": "ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488",
}
for name, expected in pins.items():
    actual = hashlib.sha256(bundle.live(name).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"pin mismatch {name}")
added = [name for name, before in bundle.TARGETS.items() if before is None]
for name in added:
    if bundle.live(name).exists():
        raise SystemExit(f"still present {name}")
print("rollback-ok", len(pins), len(added))
PY
```

`rollback-ok` must be `3 23`.

Controlled interrupt. Install again only after the rollback check above. `strace` fails the third `rename` and leaves the installer process alive so its own exception handler can restore. Do not remove the inhibit file during this step: the handler also calls `require_window()`.

```bash
sudo apt-get install -y strace
set +e
strace -f -o /var/tmp/d65-strace.txt -e inject=rename:error=EIO:when=3 python3 bundle.py install .
code=$?
set -e
test "$code" -ne 0
python3 - <<'PY'
import hashlib, bundle
pins = {
    "frontend/auth/web_hmi/app.py": "7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b",
    "frontend/auth/web_hmi/templates/index.html": "84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da",
    "owner/owner/stop_latch_test/hold_runner.py": "ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488",
}
for name, expected in pins.items():
    actual = hashlib.sha256(bundle.live(name).read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(f"interrupt pin mismatch {name}")
for name, before in bundle.TARGETS.items():
    if before is None and bundle.live(name).exists():
        raise SystemExit(f"interrupt left {name}")
print("interrupt-ok")
PY
```

If `interrupt-ok` is not printed, do not repair the tree by hand. Record the live digests and stop. A mixed tree is a failed acceptance.

Killed process, on a fresh Stage B copy. This is not the EIO test. `SIGKILL` skips the installer's exception handler. The tree must be partial, and only then does the normal rollback run:

```bash
set +e
PYTHONDONTWRITEBYTECODE=1 strace -f -o /var/tmp/d65-kill.txt -e inject=rename:signal=KILL:when=3 python3 bundle.py install .
code=$?
set -e
test "$code" -ne 0
python3 bundle.py rollback .
```

`rollback-ok` must again be `3 23`. Ubuntu 24.04 on this machine issues `rename`, so `inject=rename` matches the syscall.

## Still blocked

Passing this runbook inside WSL does not authorize a rover install. LIVE INSTALLATION and LIVE MISSION stay blocked. POWER1 and hardware acceptance stay pending.
