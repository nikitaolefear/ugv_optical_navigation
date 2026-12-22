#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env
ugv_beta1_load_tokens_all
ugv_beta1_refuse_live
ugv_beta1_require_token BETA_OPERATOR
ugv_beta1_require_token BETA_ENGINEER
ugv_beta1_require_token BETA_SIMULATOR
mkdir -p "$BETA1_DATA"
exec "$(ugv_beta1_python)" "$HERE/start_backend.py"
