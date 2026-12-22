#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env

if command -v systemctl >/dev/null 2>&1 && [[ "${UGV_BETA1_USE_SYSTEMD:-0}" == "1" ]]; then
  systemctl stop ugv-beta1-demo.target || true
  systemctl stop ugv-beta1-frontend.service ugv-beta1-simulator-owner.service ugv-beta1-backend.service || true
  exit 0
fi

RUNTIME="${UGV_BETA1_RUNTIME:-$UGV_BETA1_ROOT/BETA1-LINUX/runtime}"
for name in frontend owner backend; do
  pid_file="$RUNTIME/$name.pid"
  if [[ -f "$pid_file" ]]; then
    pid="$(cat "$pid_file")"
    if kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
      sleep 0.3
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$pid_file"
  fi
done
echo "DEMO_STOPPED"
