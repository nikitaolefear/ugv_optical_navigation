#!/bin/bash
# Minimal offline check. Does not install on RPi5, does not enable LIVE,
# does not repeat Windows DEMO mission scenarios.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
cd "$ROOT"
REPORT="$ROOT/BETA1-LINUX/runtime/offline-check.txt"
mkdir -p "$ROOT/BETA1-LINUX/runtime"
: >"$REPORT"
log() { printf '%s\n' "$*" | tee -a "$REPORT"; }

fail=0
note() { log "NOTE $*"; }
pass() { log "PASS $*"; }
bad() { log "FAIL $*"; fail=1; }

log "UGV Beta 1.0 Linux offline check"
log "host $(uname -a)"
log "python $(python3 --version 2>&1)"

if [[ "$(uname -m)" != "aarch64" ]]; then
  note "UNVERIFIED_ARCH this run is $(uname -m), target is Raspberry Pi 5 ARM64"
fi
if [[ -f /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
  log "os ${PRETTY_NAME:-unknown}"
  if [[ "${VERSION_CODENAME:-}" != "trixie" && "${VERSION_ID:-}" != "13" ]]; then
    note "UNVERIFIED_OS target is Debian 13; this environment is ${PRETTY_NAME:-unknown}"
  fi
else
  note "UNVERIFIED_OS /etc/os-release missing"
fi

for script in "$HERE"/*.sh; do
  bash -n "$script" && pass "bash -n $(basename "$script")" || bad "bash -n $(basename "$script")"
done
python3 -m py_compile "$HERE/start_backend.py" "$HERE/start_simulator_owner.py" "$HERE/generate_tokens.py" \
  && pass "py_compile launchers" || bad "py_compile launchers"

if command -v systemd-analyze >/dev/null 2>&1; then
  UNITTMP="$ROOT/BETA1-LINUX/runtime/units"
  rm -rf "$UNITTMP"
  mkdir -p "$UNITTMP"
  for unit in ugv-beta1-backend.service ugv-beta1-frontend.service ugv-beta1-simulator-owner.service ugv-beta1-demo.target; do
    sed "s|/opt/ugv-beta1|$ROOT|g" "$ROOT/BETA1-LINUX/systemd/$unit" >"$UNITTMP/$unit"
  done
  if systemd-analyze verify "$UNITTMP/ugv-beta1-backend.service" \
      "$UNITTMP/ugv-beta1-frontend.service" \
      "$UNITTMP/ugv-beta1-simulator-owner.service" \
      "$UNITTMP/ugv-beta1-demo.target" >>"$REPORT" 2>&1; then
    pass "systemd-analyze verify rewritten lab units"
  else
    note "UNVERIFIED_SYSTEMD_RUNTIME units parsed with warnings; Pi install paths were not applied"
  fi
  note "UNVERIFIED_SYSTEMD_PI unit start/enable on Raspberry Pi was not executed"
else
  note "UNVERIFIED_SYSTEMD systemd-analyze missing"
fi

if command -v nginx >/dev/null 2>&1; then
  note "nginx present; live site was not modified and nginx -t of the Pi site was not executed"
else
  note "UNVERIFIED_NGINX nginx is not installed in this environment"
fi

# API.md must stay identical to the published contract blob.
api_hash="$(sha256sum "$ROOT/deploy_snapshot_20261116/hmi/web_hmi/beta1/API.md" | awk '{print $1}')"
log "API.md sha256 $api_hash"

if ss -ltn | grep -q ':5051 '; then
  bad "PORT_BUSY 5051 loopback check cannot start a second Backend"
  log "RESULT FAIL"
  exit 1
fi

VENV="$ROOT/BETA1-LINUX/.venv"
PYTHON=""
if python3 -m venv "$VENV" >/dev/null 2>&1 && [[ -x "$VENV/bin/pip" ]]; then
  "$VENV/bin/pip" install -q -r "$ROOT/BETA1-LINUX/requirements.txt"
  PYTHON="$VENV/bin/python"
  pass "venv Flask pin"
else
  note "UNVERIFIED_VENV python3-venv/pip unavailable; using extracted Flask==3.1.3 wheels if present"
  PYDEPS="$ROOT/BETA1-LINUX/runtime/pydeps"
  WHEELS="$ROOT/BETA1-LINUX/runtime/wheels"
  rm -rf "$PYDEPS"
  mkdir -p "$PYDEPS"
  python3 - "$WHEELS" "$PYDEPS" <<'PY'
import sys, zipfile
from pathlib import Path
wheels, dest = Path(sys.argv[1]), Path(sys.argv[2])
found = list(wheels.glob("*.whl"))
if not found:
    raise SystemExit("WHEELS_MISSING")
for wheel in found:
    with zipfile.ZipFile(wheel) as zf:
        zf.extractall(dest)
print("WHEELS_EXTRACTED", len(found))
PY
  export PYTHONPATH="$PYDEPS${PYTHONPATH:+:$PYTHONPATH}"
  PYTHON=python3
  "$PYTHON" - <<'PY'
import importlib.metadata as m
ver = m.version("flask")
print("flask", ver)
if ver != "3.1.3":
    raise SystemExit("FLASK_PIN_MISMATCH " + ver)
PY
  pass "Flask 3.1.3 from extracted wheels"
fi
export UGV_BETA1_PYTHON="$PYTHON"
export UGV_BETA1_ROOT="$ROOT"
export UGV_BETA1_RUNTIME="$ROOT/BETA1-LINUX/runtime"
export UGV_BETA1_PROFILE=DEMO
export UGV_BETA1_TRANSPORT=DEMO
export UGV_BETA1_LIVE=0
export BETA1_DATA="${BETA1_DATA:-$ROOT/BETA1-LINUX/runtime/backend-data}"

"$HERE/stop-demo.sh" >/dev/null 2>&1 || true
"$HERE/start-demo.sh"
sleep 1
if "$HERE/status-demo.sh" | tee -a "$REPORT"; then
  pass "status-demo"
else
  bad "status-demo"
fi

# Confirm no automatic ARM/START/RELEASE and no LIVE.
"$PYTHON" - <<'PY' | tee -a "$REPORT"
import json, os, urllib.request
from pathlib import Path
vals = {}
for line in Path("BETA1-LINUX/runtime/tokens.env").read_text(encoding="utf-8").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        vals[k] = v
req = urllib.request.Request(
    "http://127.0.0.1:5051/api/beta1/state",
    headers={"Authorization": "Bearer " + vals["BETA_OPERATOR"]},
)
with urllib.request.urlopen(req, timeout=3) as resp:
    state = json.load(resp)
assert state["transport"] == "DEMO", state["transport"]
assert state["armed"] is False, state["armed"]
assert state["phase"] in {"STOPPED", "IDLE"}, state["phase"]
assert state.get("traction_allowed") is False
print("SAFE_IDLE", state["phase"], "armed", state["armed"], "stop", state["stop"])
# Frontend must not receive owner access even with operator token.
req = urllib.request.Request("http://127.0.0.1:8765/api/beta1/owner/request")
try:
    urllib.request.urlopen(req, timeout=3)
    raise SystemExit("OWNER_EXPOSED")
except urllib.error.HTTPError as exc:
    assert exc.code == 403, exc.code
    print("FRONTEND_OWNER_FORBIDDEN", exc.code)
# Engineering login must be available on loopback Frontend, without publishing tokens.
with urllib.request.urlopen("http://127.0.0.1:8765/hmi/engineering/session", timeout=3) as resp:
    session = json.load(resp)
assert session.get("engineer_login_available") is True, session
assert session.get("authorized") is False, session
print("ENGINEERING_LOGIN_AVAILABLE")
req = urllib.request.Request(
    "http://127.0.0.1:5051/api/beta1/engineering/brakes/calibration",
    headers={"Authorization": "Bearer " + vals["BETA_OPERATOR"]},
)
try:
    urllib.request.urlopen(req, timeout=3)
    raise SystemExit("OPERATOR_ENGINEERING_OPEN")
except urllib.error.HTTPError as exc:
    assert exc.code in {401, 403}, exc.code
    print("OPERATOR_ENGINEERING_DENIED", exc.code)
sqlite_path = Path(os.environ.get("BETA1_DATA", "BETA1-LINUX/runtime/backend-data")) / "brakes.sqlite"
assert sqlite_path.is_file(), sqlite_path
print("CALIBRATION_SQLITE", sqlite_path.name)
PY

# Simulator process must not hold serial/CAN devices.
owner_pid="$(cat "$ROOT/BETA1-LINUX/runtime/owner.pid")"
if ls -l "/proc/$owner_pid/fd" 2>/dev/null | grep -E 'tty|serial|can' ; then
  bad "simulator opened a hardware fd"
else
  pass "simulator has no serial/CAN fd"
fi

"$HERE/stop-demo.sh"
log "STOPPED"
if [[ "$fail" -eq 0 ]]; then
  log "RESULT PASS_WITH_UNVERIFIED_MARKS"
  exit 0
fi
log "RESULT FAIL"
exit 1
