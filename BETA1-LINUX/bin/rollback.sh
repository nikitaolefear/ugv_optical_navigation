#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
source "$HERE/common.sh"
ugv_beta1_load_env
SRC="${1:-}"
if [[ -z "$SRC" || ! -d "$SRC" ]]; then
  echo "Usage: rollback.sh /var/backups/ugv-beta1/<stamp>" >&2
  exit 2
fi
if command -v systemctl >/dev/null 2>&1; then
  systemctl stop ugv-beta1-demo.target ugv-beta1-frontend.service ugv-beta1-simulator-owner.service ugv-beta1-backend.service 2>/dev/null || true
fi
if [[ -f "$SRC/opt-ugv-beta1.tgz" ]]; then
  tar -C /opt -xzf "$SRC/opt-ugv-beta1.tgz"
fi
if [[ -f "$SRC/etc-ugv-beta1.tgz" ]]; then
  tar -C /etc -xzf "$SRC/etc-ugv-beta1.tgz"
fi
if [[ -f "$SRC/var-lib-ugv-beta1.tgz" ]]; then
  tar -C /var/lib -xzf "$SRC/var-lib-ugv-beta1.tgz"
fi
if [[ -f "$SRC/beta1-data.tgz" && -n "${BETA1_DATA:-}" ]]; then
  mkdir -p "$(dirname "$BETA1_DATA")"
  tar -C "$(dirname "$BETA1_DATA")" -xzf "$SRC/beta1-data.tgz"
fi
if [[ -f "$SRC/brakes.sqlite" && -n "${BETA1_DATA:-}" ]]; then
  mkdir -p "$BETA1_DATA"
  cp -a "$SRC/brakes.sqlite" "$BETA1_DATA/brakes.sqlite"
fi
for unit in ugv-beta1-backend.service ugv-beta1-frontend.service ugv-beta1-simulator-owner.service ugv-beta1-demo.target; do
  if [[ -f "$SRC/$unit" ]]; then
    cp -a "$SRC/$unit" "/etc/systemd/system/$unit"
  fi
done
if command -v systemctl >/dev/null 2>&1; then
  systemctl daemon-reload
fi
echo "ROLLBACK_OK existing ugv-hmi and serial Owner were not modified"
echo "LIVE was not activated. Units remain stopped until a controlled start."
