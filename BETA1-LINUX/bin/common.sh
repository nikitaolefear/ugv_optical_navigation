#!/bin/bash
# Shared helpers for the Beta 1.0 Linux DEMO package.
# Does not start LIVE, does not open serial, does not ARM/START/RELEASE.

ugv_beta1_root() {
  if [[ -n "${UGV_BETA1_ROOT:-}" ]]; then
    printf '%s\n' "$UGV_BETA1_ROOT"
    return
  fi
  local here
  here="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
  printf '%s\n' "$here"
}

ugv_beta1_source_file() {
  local file="$1"
  if [[ -f "$file" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "$file"
    set +a
  fi
}

ugv_beta1_load_env() {
  local env_file="${UGV_BETA1_ENV:-}"
  if [[ -z "$env_file" && -f /etc/ugv-beta1/demo.env ]]; then
    env_file=/etc/ugv-beta1/demo.env
  fi
  if [[ -n "$env_file" ]]; then
    ugv_beta1_source_file "$env_file"
  fi
  export UGV_BETA1_ROOT="${UGV_BETA1_ROOT:-$(ugv_beta1_root)}"
  export UGV_BETA1_PROFILE="${UGV_BETA1_PROFILE:-DEMO}"
  export UGV_BETA1_TRANSPORT="${UGV_BETA1_TRANSPORT:-DEMO}"
  export BETA1_BIND="${BETA1_BIND:-127.0.0.1}"
  export BETA1_BACKEND_PORT="${BETA1_BACKEND_PORT:-5051}"
  export BETA1_FRONTEND_PORT="${BETA1_FRONTEND_PORT:-8765}"
  export BETA1_DATA="${BETA1_DATA:-${UGV_BETA1_DATA:-$UGV_BETA1_ROOT/BETA1-LINUX/runtime/backend-data}}"
  export BETA1_BACKEND_ROOT="${BETA1_BACKEND_ROOT:-$UGV_BETA1_ROOT/deploy_snapshot_20261116/hmi/web_hmi}"
  export BETA1_PROFILE="${BETA1_PROFILE:-$UGV_BETA1_ROOT/BETA1-SIMULATOR/profile_corridor_25m.json}"
  export BETA1_BACKEND_URL="${BETA1_BACKEND_URL:-http://127.0.0.1:${BETA1_BACKEND_PORT}}"
}

ugv_beta1_load_tokens_all() {
  local token_file="${UGV_BETA1_TOKENS:-}"
  if [[ -z "$token_file" ]]; then
    if [[ -f /etc/ugv-beta1/tokens.env ]]; then
      token_file=/etc/ugv-beta1/tokens.env
    else
      token_file="$(ugv_beta1_root)/BETA1-LINUX/runtime/tokens.env"
    fi
  fi
  ugv_beta1_source_file "$token_file"
}

ugv_beta1_refuse_live() {
  local profile="${UGV_BETA1_PROFILE:-DEMO}"
  local transport="${UGV_BETA1_TRANSPORT:-DEMO}"
  if [[ "${profile^^}" != "DEMO" || "${transport^^}" != "DEMO" ]]; then
    echo "REFUSE_NON_DEMO" >&2
    exit 2
  fi
  if [[ "${UGV_BETA1_LIVE:-0}" == "1" ]]; then
    echo "REFUSE_LIVE" >&2
    exit 2
  fi
}

ugv_beta1_python() {
  if [[ -n "${UGV_BETA1_PYTHON:-}" ]]; then
    printf '%s\n' "$UGV_BETA1_PYTHON"
    return
  fi
  local root
  root="$(ugv_beta1_root)"
  if [[ -x "$root/BETA1-LINUX/.venv/bin/python" ]]; then
    printf '%s\n' "$root/BETA1-LINUX/.venv/bin/python"
    return
  fi
  if [[ -x /opt/ugv-beta1/BETA1-LINUX/.venv/bin/python ]]; then
    printf '%s\n' /opt/ugv-beta1/BETA1-LINUX/.venv/bin/python
    return
  fi
  printf '%s\n' python3
}

ugv_beta1_require_token() {
  local role="$1"
  local value="${!role:-}"
  if [[ -z "$value" || "${#value}" -lt 16 ]]; then
    echo "TOKENS_MISSING $role" >&2
    exit 2
  fi
}
