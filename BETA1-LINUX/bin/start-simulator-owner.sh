#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env
if [[ -f /etc/ugv-beta1/simulator.env ]]; then
  ugv_beta1_source_file /etc/ugv-beta1/simulator.env
elif [[ -z "${BETA_SIMULATOR:-}" ]]; then
  ugv_beta1_load_tokens_all
fi
ugv_beta1_refuse_live
ugv_beta1_require_token BETA_SIMULATOR
unset BETA_OPERATOR || true
unset BETA_ENGINEER || true
exec "$(ugv_beta1_python)" "$HERE/start_simulator_owner.py"
