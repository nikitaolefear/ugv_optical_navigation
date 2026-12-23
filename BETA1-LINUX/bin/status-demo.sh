#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env
ugv_beta1_load_tokens_all

if command -v systemctl >/dev/null 2>&1 && [[ "${UGV_BETA1_USE_SYSTEMD:-0}" == "1" ]]; then
  systemctl --no-pager --full status ugv-beta1-backend.service ugv-beta1-frontend.service ugv-beta1-simulator-owner.service || true
fi

PYTHON="$(ugv_beta1_python)"
"$PYTHON" - "$BETA_OPERATOR" <<'PY'
import json, sys, urllib.request
token = sys.argv[1]
req = urllib.request.Request(
    "http://127.0.0.1:5051/api/beta1/state",
    headers={"Authorization": "Bearer " + token},
)
with urllib.request.urlopen(req, timeout=3) as resp:
    state = json.load(resp)
print("transport", state.get("transport"))
print("fresh", state.get("fresh"))
print("armed", state.get("armed"))
print("phase", state.get("phase"))
print("stop", state.get("stop"))
print("service", state.get("service"))
print("traction_allowed", state.get("traction_allowed"))
print("engineering_active", state.get("engineering_active"))
print("position_m", (state.get("telemetry") or {}).get("position_m"))
if state.get("transport") != "DEMO":
    raise SystemExit("STATUS_FAIL transport")
if state.get("armed") is True:
    raise SystemExit("STATUS_FAIL armed")
PY

code="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8765/ || true)"
echo "frontend_http $code"
owner_code="$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8765/api/beta1/owner/request || true)"
echo "frontend_owner_http $owner_code"
if [[ "$owner_code" != "403" ]]; then
  echo "STATUS_FAIL owner endpoint must stay forbidden on Frontend" >&2
  exit 1
fi
eng_session="$(curl -s http://127.0.0.1:8765/hmi/engineering/session || true)"
echo "frontend_engineering_session $eng_session"
"$PYTHON" - "$eng_session" <<'PY'
import json, sys
payload = json.loads(sys.argv[1] or "{}")
if payload.get("engineer_login_available") is not True:
    raise SystemExit("STATUS_FAIL engineering login unavailable")
if payload.get("authorized") is True:
    raise SystemExit("STATUS_FAIL engineering session must start unauthorized")
print("ENGINEERING_LOGIN_AVAILABLE")
PY
if [[ -f "$BETA1_DATA/brakes.sqlite" ]]; then
  echo "calibration_sqlite present"
else
  echo "STATUS_FAIL brakes.sqlite missing" >&2
  exit 1
fi
