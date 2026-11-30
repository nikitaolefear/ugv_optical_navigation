#!/bin/bash
# Install isolated WEB RELEASE 15 s (Owner + HMI + Lua). No RELEASE/ARM.
# Forces APPLY-only for the Lua MAVFTP window, then restores HOLD-only owner.
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
STAMP=${STAMP:-/var/lib/ugv-day30-4e59f5a}
PAYLOAD_SRC=$HERE/patches/web-release-15s/payload
OWNER_DST=$STAMP/payload/production_stop/bench_brake_link.py
HMI_PKG=/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
HMI_PAY=$STAMP/payload/frontend/auth/web_hmi/static/brakes.js
LUA_NEW=$PAYLOAD_SRC/pixhawk/ugv_brake.lua
LUA_ATTESTED=$STAMP/candidate.lua
BACKUP=$STAMP/web-release-15s-backup-$(date -u +%Y%m%dT%H%M%SZ)
UNIT=ugv-hmi.service
UNITS=(ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service)
SOCK=/run/ugv-pixhawk-control/backend.sock
LUA_PY=${LUA_PY:-/opt/ugv-disarm/venv-owner/bin/python}
PHASE=pre

die() { echo "REFUSED: $*" >&2; exit 1; }
need() { [[ -f $1 ]] || die "missing $1"; }

need "$PAYLOAD_SRC/production_stop/bench_brake_link.py"
need "$PAYLOAD_SRC/frontend/brakes.js"
need "$LUA_NEW"
need "$OWNER_DST"
need "$HMI_PKG"
need "$LUA_ATTESTED"
need "$HERE/web-direct-lua-install.py"
need "$LUA_PY"
[[ -f /run/ugv-disarm-policy/inhibit ]] || die "inhibit missing"
systemctl is-active --quiet "$UNIT" || die "$UNIT not active"
# Avoid pipefail+grep -q SIGPIPE false failure.
unit_cat=$(mktemp)
systemctl cat "$UNIT" >"$unit_cat"
grep -qF 'brake-hold-only' "$unit_cat" || { rm -f "$unit_cat"; die "HOLD-only required"; }
rm -f "$unit_cat"

EXP_OWNER=$(sha256sum "$PAYLOAD_SRC/production_stop/bench_brake_link.py" | awk '{print $1}')
EXP_HMI=$(sha256sum "$PAYLOAD_SRC/frontend/brakes.js" | awk '{print $1}')
EXP_LUA=$(sha256sum "$LUA_NEW" | awk '{print $1}')

clear_sock() {
  if [[ -S $SOCK || -e $SOCK ]]; then
    rm -f -- "$SOCK" || die "cannot clear $SOCK"
  fi
}

stop_owner() {
  systemctl stop "${UNITS[@]}" || true
  clear_sock
}

start_hold() {
  clear_sock
  systemctl start ugv-hmi.service
  systemctl start ugv-command-gateway.service ugv-hmi-auth.service
  systemctl is-active --quiet ugv-hmi.service || die "ugv-hmi failed to start"
  systemctl is-active --quiet ugv-hmi-auth.service || die "ugv-hmi-auth failed to start"
}

force_apply_only() {
  # Safe Lua maintenance gate: APPLY_ONLY=1, SERVICE=0, 999/999.
  "$LUA_PY" - <<'PY'
import time
from pathlib import Path
from pymavlink import mavutil
from pymavlink.dialects.v20 import ardupilotmega as mav

port = Path('/dev/ttyACM1')
assert port.exists(), 'missing ttyACM1'
conn = mavutil.mavlink_connection(str(port), baud=115200, source_system=255,
                                  source_component=190, autoreconnect=False)
try:
    hb = conn.recv_match(type='HEARTBEAT', blocking=True, timeout=5)
    assert hb and hb.autopilot == 3 and not (hb.base_mode & 128) and hb.custom_mode == 4, 'HOLD/DISARMED required'
    def get(name):
        conn.mav.param_request_read_send(1, 1, name.encode(), -1)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            row = conn.recv_match(type='PARAM_VALUE', blocking=True, timeout=.25)
            if row and row.param_id == name:
                return row.param_value
        raise RuntimeError(f'no {name}')
    def setp(name, value):
        if get(name) == value:
            return
        conn.mav.param_set_send(1, 1, name.encode(), float(value), mav.MAV_PARAM_TYPE_REAL32)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            row = conn.recv_match(type='PARAM_VALUE', blocking=True, timeout=.25)
            if row and row.param_id == name and row.param_value == float(value):
                assert get(name) == float(value)
                return
        raise RuntimeError(f'set failed {name}')
    setp('UGVB_APPLY_ONLY', 1)
    setp('UGVB_SERVICE', 0)
    conn.mav.command_long_send(1, 1, mav.MAV_CMD_SCRIPTING, 0, mav.SCRIPTING_CMD_STOP_AND_RESTART, 0,0,0,0,0,0)
    ack = conn.recv_match(type='COMMAND_ACK', blocking=True, timeout=5)
    assert ack and ack.command == mav.MAV_CMD_SCRIPTING and ack.result == mav.MAV_RESULT_ACCEPTED
    time.sleep(1)
    assert get('UGVB_APPLY_ONLY') == 1 and get('UGVB_SERVICE') == 0
    conn.mav.command_long_send(1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0, mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW, 0,0,0,0,0,0)
    servo = conn.recv_match(type='SERVO_OUTPUT_RAW', blocking=True, timeout=5)
    assert servo and (servo.servo5_raw, servo.servo6_raw) == (999, 999), (servo.servo5_raw, servo.servo6_raw)
    print('APPLY-only gate OK: SERVICE=0 PWM=999/999', flush=True)
finally:
    conn.close()
PY
}

rollback() {
  echo "ROLLBACK from phase=$PHASE backup=$BACKUP" >&2
  stop_owner || true
  if [[ -f $BACKUP/bench_brake_link.py ]]; then
    install -m 644 -o root -g root "$BACKUP/bench_brake_link.py" "$OWNER_DST" || true
  fi
  if [[ -f $BACKUP/brakes-package.js ]]; then
    install -m 644 -o root -g root "$BACKUP/brakes-package.js" "$HMI_PKG" || true
  fi
  if [[ -f $BACKUP/brakes-payload.js && -f $HMI_PAY ]]; then
    install -m 644 -o root -g root "$BACKUP/brakes-payload.js" "$HMI_PAY" || true
  fi
  if [[ -f $BACKUP/lua-swap-pending ]]; then
    "$LUA_PY" -I "$HERE/web-direct-lua-install.py" restore "$BACKUP" "$BACKUP/pixhawk-original.lua" || true
  elif [[ -f $BACKUP/candidate.lua ]]; then
    install -m 600 -o root -g root "$BACKUP/candidate.lua" "$LUA_ATTESTED" || true
  fi
  # Best-effort return to APPLY-only after failed swap attempts.
  force_apply_only || true
  start_hold || true
  echo "Rollback attempted. Inspect $BACKUP" >&2
}

trap 'rc=$?; if (( rc != 0 )); then rollback; fi; exit $rc' ERR

mkdir -p -m 700 "$BACKUP"
cp -a -- "$OWNER_DST" "$BACKUP/bench_brake_link.py"
cp -a -- "$HMI_PKG" "$BACKUP/brakes-package.js"
[[ -f $HMI_PAY ]] && cp -a -- "$HMI_PAY" "$BACKUP/brakes-payload.js"
cp -a -- "$LUA_ATTESTED" "$BACKUP/candidate.lua"
printf '%s\n' "$EXP_OWNER" >"$BACKUP/expected-owner.sha256"
printf '%s\n' "$EXP_HMI" >"$BACKUP/expected-hmi.sha256"
printf '%s\n' "$EXP_LUA" >"$BACKUP/expected-lua.sha256"
{
  echo "commit_ref=8cfc46e"
  echo "backup=$BACKUP"
  date -u +%Y-%m-%dT%H:%M:%SZ
} >"$BACKUP/MANIFEST.txt"

PHASE=owner-hmi
stop_owner
install -m 644 -o root -g root "$PAYLOAD_SRC/production_stop/bench_brake_link.py" "$OWNER_DST"
install -m 644 -o root -g root "$PAYLOAD_SRC/frontend/brakes.js" "$HMI_PKG"
if [[ -f $HMI_PAY ]]; then
  install -m 644 -o root -g root "$PAYLOAD_SRC/frontend/brakes.js" "$HMI_PAY"
fi
[[ $(sha256sum "$OWNER_DST" | awk '{print $1}') == "$EXP_OWNER" ]] || die "Owner hash mismatch after copy"
[[ $(sha256sum "$HMI_PKG" | awk '{print $1}') == "$EXP_HMI" ]] || die "HMI hash mismatch after copy"

PHASE=apply-only-gate
force_apply_only

PHASE=lua
"$LUA_PY" -I "$HERE/web-direct-lua-install.py" install "$BACKUP" "$LUA_NEW"
[[ $(sha256sum "$LUA_ATTESTED" | awk '{print $1}') == "$EXP_LUA" ]] || die "Attested Lua hash mismatch"

PHASE=restart
start_hold
sleep 2
systemctl is-active --quiet ugv-hmi.service || die "ugv-hmi inactive after install"

PHASE=done
trap - ERR
{
  echo "installed_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "owner_sha256=$EXP_OWNER"
  echo "hmi_sha256=$EXP_HMI"
  echo "lua_sha256=$EXP_LUA"
  echo "backup=$BACKUP"
} | tee "$BACKUP/INSTALL-OK.txt"
echo "WEB RELEASE 15s installed. No RELEASE performed. Backup: $BACKUP"
