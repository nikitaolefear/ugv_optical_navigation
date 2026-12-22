#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env
if [[ -f /etc/ugv-beta1/operator.env ]]; then
  ugv_beta1_source_file /etc/ugv-beta1/operator.env
elif [[ -z "${BETA_OPERATOR:-}" ]]; then
  ugv_beta1_load_tokens_all
fi
ugv_beta1_refuse_live
ugv_beta1_require_token BETA_OPERATOR
unset BETA_ENGINEER || true
unset BETA_SIMULATOR || true
FRONTEND="$UGV_BETA1_ROOT/hmi/beta1-frontend"
cd "$FRONTEND"
exec "$(ugv_beta1_python)" "$FRONTEND/serve.py" --host 127.0.0.1 --port "${BETA1_FRONTEND_PORT}"
