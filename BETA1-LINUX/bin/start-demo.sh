#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env
ugv_beta1_refuse_live

if command -v systemctl >/dev/null 2>&1 && [[ "${UGV_BETA1_USE_SYSTEMD:-0}" == "1" ]]; then
  systemctl start ugv-beta1-demo.target
  exit 0
fi

RUNTIME="${UGV_BETA1_RUNTIME:-$UGV_BETA1_ROOT/BETA1-LINUX/runtime}"
mkdir -p "$RUNTIME" "$BETA1_DATA"
ugv_beta1_load_tokens_all
PYTHON="$(ugv_beta1_python)"
"$PYTHON" "$HERE/generate_tokens.py" "$RUNTIME/tokens.env"
ugv_beta1_load_tokens_all

start_one() {
  local name="$1"
  local script="$2"
  local pid_file="$RUNTIME/$name.pid"
  if [[ -f "$pid_file" ]] && kill -0 "$(cat "$pid_file")" 2>/dev/null; then
    echo "ALREADY_RUNNING $name"
    return
  fi
  nohup "$script" >"$RUNTIME/$name.log" 2>&1 &
  echo $! >"$pid_file"
}

start_one backend "$HERE/start-backend.sh"
for _ in $(seq 1 40); do
  if "$PYTHON" - "$BETA_OPERATOR" >/dev/null 2>&1 <<'PY'
import json, sys, urllib.request
token = sys.argv[1]
req = urllib.request.Request(
    "http://127.0.0.1:5051/api/beta1/state",
    headers={"Authorization": "Bearer " + token},
)
with urllib.request.urlopen(req, timeout=1) as resp:
    json.load(resp)
PY
  then
    break
  fi
  sleep 0.25
done
if ! "$PYTHON" - "$BETA_OPERATOR" <<'PY'
import json, sys, urllib.request
token = sys.argv[1]
req = urllib.request.Request(
    "http://127.0.0.1:5051/api/beta1/state",
    headers={"Authorization": "Bearer " + token},
)
with urllib.request.urlopen(req, timeout=2) as resp:
    state = json.load(resp)
if state.get("transport") != "DEMO":
    raise SystemExit("BACKEND_NOT_DEMO")
PY
then
  echo "BACKEND_START_FAIL" >&2
  exit 1
fi
start_one owner "$HERE/start-simulator-owner.sh"
start_one frontend "$HERE/start-frontend.sh"
echo "DEMO_STARTED http://127.0.0.1:${BETA1_FRONTEND_PORT}/"
echo "TRANSPORT=DEMO LIVE=forbidden AUTO_ARM=forbidden"
