set -euo pipefail
HERE=/home/ugvs2/day30-web-fail-1805-fix
STAMP=/var/lib/ugv-day30-4e59f5a
LUA_NEW=$HERE/payload/pixhawk/ugv_brake.lua
HMI_NEW=$HERE/payload/frontend/brakes.js
REC_NEW=$HERE/web_no_elrs_physical_cycle.py
LUA_ATTESTED=$STAMP/candidate.lua
HMI_PKG=/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
HMI_PAY=$STAMP/payload/frontend/auth/web_hmi/static/brakes.js
REC_A=/home/ugvs2/day30-web-ready-fix/web_no_elrs_physical_cycle.py
REC_B=/home/ugvs2/day30-web-release-15s/web_no_elrs_physical_cycle.py
LUA_PY=/opt/ugv-disarm/venv-owner/bin/python
BACKUP=$STAMP/web-fail-1805-fix-backup-$(date -u +%Y%m%dT%H%M%SZ)
UNITS=(ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service)
SOCK=/run/ugv-pixhawk-control/backend.sock
PHASE=pre

EXP_LUA=b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf
EXP_HMI=0937566bec8b39bb6cb69f7fb8dbb86dce825cc8e69e39b60367076e0e265051
EXP_REC=b7c90efdb43b2ae6630c21d490630d433388044985574ae873b40fc84bfc1d1d

die() { echo "REFUSED: $*" >&2; exit 1; }
need() { [[ -f $1 ]] || die "missing $1"; }

need "$LUA_NEW"; need "$HMI_NEW"; need "$REC_NEW"
need "$HERE/web-direct-lua-install.py"; need "$LUA_PY"
[[ -f /run/ugv-disarm-policy/inhibit ]] || die "inhibit missing"
systemctl is-active --quiet ugv-hmi.service || die "ugv-hmi inactive"
[[ $(sha256sum "$LUA_NEW" | awk '{print $1}') == "$EXP_LUA" ]] || die "payload lua hash"
[[ $(sha256sum "$HMI_NEW" | awk '{print $1}') == "$EXP_HMI" ]] || die "payload hmi hash"
[[ $(sha256sum "$REC_NEW" | awk '{print $1}') == "$EXP_REC" ]] || die "payload recorder hash"

clear_sock() { [[ -e $SOCK || -S $SOCK ]] && rm -f -- "$SOCK" || true; }
stop_owner() { systemctl stop "${UNITS[@]}" || true; clear_sock; }
start_hold() {
  clear_sock
  systemctl start ugv-hmi.service
  systemctl start ugv-command-gateway.service ugv-hmi-auth.service
  systemctl is-active --quiet ugv-hmi.service || die "ugv-hmi failed"
  systemctl is-active --quiet ugv-hmi-auth.service || die "ugv-hmi-auth failed"
}

force_apply_only() {
  "$LUA_PY" - <<'PY'
import time
from pathlib import Path
from pymavlink import mavutil
from pymavlink.dialects.v20 import ardupilotmega as mav
conn = mavutil.mavlink_connection('/dev/ttyACM1', baud=115200, source_system=255,
                                  source_component=190, autoreconnect=False)
try:
    hb = conn.wait_heartbeat(timeout=5)
    assert hb and not (hb.base_mode & 128) and hb.custom_mode == 4
    def get(name):
        for _ in range(5):
            conn.mav.param_request_read_send(1, 1, name.encode('ascii'), -1)
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                row = conn.recv_match(type='PARAM_VALUE', blocking=True, timeout=.25)
                if row and row.param_id.rstrip('\x00') == name:
                    return row.param_value
        raise RuntimeError(name)
    def setp(name, value):
        if get(name) == float(value):
            return
        conn.mav.param_set_send(1, 1, name.encode(), float(value), mav.MAV_PARAM_TYPE_REAL32)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            row = conn.recv_match(type='PARAM_VALUE', blocking=True, timeout=.25)
            if row and row.param_id.rstrip('\x00') == name and row.param_value == float(value):
                assert get(name) == float(value); return
        raise RuntimeError('set '+name)
    setp('UGVB_APPLY_ONLY', 1)
    setp('UGVB_SERVICE', 0)
    conn.mav.command_long_send(1, 1, mav.MAV_CMD_SCRIPTING, 0, mav.SCRIPTING_CMD_STOP_AND_RESTART, 0,0,0,0,0,0)
    ack = conn.recv_match(type='COMMAND_ACK', blocking=True, timeout=5)
    assert ack and ack.command == mav.MAV_CMD_SCRIPTING and ack.result == 0
    time.sleep(1)
    assert get('UGVB_APPLY_ONLY') == 1 and get('UGVB_SERVICE') == 0
    conn.mav.command_long_send(1, 1, mav.MAV_CMD_REQUEST_MESSAGE, 0, mav.MAVLINK_MSG_ID_SERVO_OUTPUT_RAW, 0,0,0,0,0,0)
    s = conn.recv_match(type='SERVO_OUTPUT_RAW', blocking=True, timeout=5)
    assert (s.servo5_raw, s.servo6_raw) == (999, 999)
    print('APPLY-only gate OK', flush=True)
finally:
    conn.close()
PY
}

rollback() {
  echo "ROLLBACK phase=$PHASE backup=$BACKUP" >&2
  stop_owner || true
  [[ -f $BACKUP/brakes-package.js ]] && install -m 644 -o root -g root "$BACKUP/brakes-package.js" "$HMI_PKG" || true
  [[ -f $BACKUP/brakes-payload.js && -f $HMI_PAY ]] && install -m 644 -o root -g root "$BACKUP/brakes-payload.js" "$HMI_PAY" || true
  [[ -f $BACKUP/web_no_elrs_physical_cycle.py ]] && install -m 644 -o ugvs2 -g ugvs2 "$BACKUP/web_no_elrs_physical_cycle.py" "$REC_A" || true
  [[ -f $BACKUP/web_no_elrs_physical_cycle-15s.py && -f $REC_B ]] && install -m 644 -o ugvs2 -g ugvs2 "$BACKUP/web_no_elrs_physical_cycle-15s.py" "$REC_B" || true
  if [[ -f $BACKUP/lua-swap-pending ]]; then
    "$LUA_PY" -I "$HERE/web-direct-lua-install.py" restore "$BACKUP" "$BACKUP/pixhawk-original.lua" || true
  elif [[ -f $BACKUP/candidate.lua ]]; then
    install -m 600 -o root -g root "$BACKUP/candidate.lua" "$LUA_ATTESTED" || true
  fi
  force_apply_only || true
  start_hold || true
  echo "Rollback attempted" >&2
}
trap 'rc=$?; if ((rc!=0)); then rollback; fi; exit $rc' ERR

mkdir -p -m 700 "$BACKUP"
cp -a -- "$HMI_PKG" "$BACKUP/brakes-package.js"
[[ -f $HMI_PAY ]] && cp -a -- "$HMI_PAY" "$BACKUP/brakes-payload.js"
cp -a -- "$LUA_ATTESTED" "$BACKUP/candidate.lua"
[[ -f $REC_A ]] && cp -a -- "$REC_A" "$BACKUP/web_no_elrs_physical_cycle.py"
[[ -f $REC_B ]] && cp -a -- "$REC_B" "$BACKUP/web_no_elrs_physical_cycle-15s.py"
{
  echo commit=9996bfa
  echo backup=$BACKUP
  echo exp_lua=$EXP_LUA
  echo exp_hmi=$EXP_HMI
  echo exp_rec=$EXP_REC
  date -u +%Y-%m-%dT%H:%M:%SZ
} >"$BACKUP/MANIFEST.txt"

# HMI + recorder first (no serial needed)
PHASE=hmi-recorder
install -m 644 -o root -g root "$HMI_NEW" "$HMI_PKG"
[[ -f $HMI_PAY ]] && install -m 644 -o root -g root "$HMI_NEW" "$HMI_PAY"
install -m 644 -o ugvs2 -g ugvs2 "$REC_NEW" "$REC_A"
mkdir -p "$(dirname "$REC_B")"
install -m 644 -o ugvs2 -g ugvs2 "$REC_NEW" "$REC_B"
[[ $(sha256sum "$HMI_PKG" | awk '{print $1}') == "$EXP_HMI" ]] || die "HMI live hash"
[[ $(sha256sum "$REC_A" | awk '{print $1}') == "$EXP_REC" ]] || die "recorder hash"

# Lua via MAVFTP (ATTESTED must still match Pixhawk until install updates it)
PHASE=lua
stop_owner
force_apply_only
"$LUA_PY" -I "$HERE/web-direct-lua-install.py" install "$BACKUP" "$LUA_NEW"
[[ $(sha256sum "$LUA_ATTESTED" | awk '{print $1}') == "$EXP_LUA" ]] || die "attested lua hash"

PHASE=restart
start_hold
# reload HMI auth to pick static brakes.js
systemctl restart ugv-hmi-auth.service
systemctl is-active --quiet ugv-hmi-auth.service || die "hmi-auth restart failed"
sleep 2

PHASE=done
trap - ERR
{
  echo installed_utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  echo owner_lua=$EXP_LUA
  echo hmi=$EXP_HMI
  echo recorder=$EXP_REC
  echo backup=$BACKUP
} | tee "$BACKUP/INSTALL-OK.txt"
echo "FAIL-1805 fix installed. No RELEASE. Backup: $BACKUP"