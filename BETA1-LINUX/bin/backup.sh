#!/bin/bash
set -euo pipefail
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="${1:-/var/backups/ugv-beta1/$STAMP}"
PREFIX="${UGV_BETA1_ROOT:-/opt/ugv-beta1}"
mkdir -p "$DEST"
if [[ -d "$PREFIX" ]]; then
  tar -C "$(dirname "$PREFIX")" -czf "$DEST/opt-ugv-beta1.tgz" "$(basename "$PREFIX")"
fi
if [[ -d /etc/ugv-beta1 ]]; then
  tar -C /etc -czf "$DEST/etc-ugv-beta1.tgz" ugv-beta1
fi
if [[ -d /var/lib/ugv-beta1 ]]; then
  tar -C /var/lib -czf "$DEST/var-lib-ugv-beta1.tgz" ugv-beta1
fi
for unit in ugv-beta1-backend.service ugv-beta1-frontend.service ugv-beta1-simulator-owner.service ugv-beta1-demo.target; do
  if [[ -f "/etc/systemd/system/$unit" ]]; then
    cp -a "/etc/systemd/system/$unit" "$DEST/"
  fi
done
if [[ -f /etc/nginx/sites-available/ugv-beta1-demo.conf ]]; then
  cp -a /etc/nginx/sites-available/ugv-beta1-demo.conf "$DEST/"
fi
echo "BACKUP_OK $DEST"
