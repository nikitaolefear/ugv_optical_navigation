#!/bin/bash
# Install Owner + HMI WEB RELEASE 15 s window. Does NOT send RELEASE.
# Lua must be uploaded separately (web-direct-lua-install.py) after this.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
PAYLOAD="$ROOT/patches/web-release-15s/payload"
STAMP="${STAMP:-/var/lib/ugv-day30-4e59f5a}"
OWNER_DST="$STAMP/payload/production_stop/bench_brake_link.py"
HMI_DST_PKG="/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js"
HMI_DST_PAY="$STAMP/payload/frontend/auth/web_hmi/static/brakes.js"
BACKUP="$STAMP/web-release-15s-backup-$(date -u +%Y%m%dT%H%M%SZ)"

require() { [[ -f "$1" ]] || { echo "missing $1" >&2; exit 1; }; }
require "$PAYLOAD/production_stop/bench_brake_link.py"
require "$PAYLOAD/frontend/brakes.js"
require "$PAYLOAD/pixhawk/ugv_brake.lua"

sudo -n true
mkdir -p "$BACKUP"
sudo -n cp -a "$OWNER_DST" "$BACKUP/bench_brake_link.py"
sudo -n cp -a "$HMI_DST_PKG" "$BACKUP/brakes-package.js" 2>/dev/null || true
[[ -f "$HMI_DST_PAY" ]] && sudo -n cp -a "$HMI_DST_PAY" "$BACKUP/brakes-payload.js" || true
sudo -n cp -a "$STAMP/candidate.lua" "$BACKUP/candidate.lua" 2>/dev/null || true

sudo -n install -m 644 "$PAYLOAD/production_stop/bench_brake_link.py" "$OWNER_DST"
sudo -n install -m 644 "$PAYLOAD/frontend/brakes.js" "$HMI_DST_PKG"
[[ -f "$HMI_DST_PAY" ]] && sudo -n install -m 644 "$PAYLOAD/frontend/brakes.js" "$HMI_DST_PAY"
sudo -n install -m 644 "$PAYLOAD/pixhawk/ugv_brake.lua" "$STAMP/candidate.lua"
# Live owner tree used by systemd
if [[ -d /var/lib/ugv-day30-4e59f5a/payload/production_stop ]]; then
  :
fi
LIVE="$(python3 - <<'PY'
import production_stop.bench_brake_link as m
print(m.__file__)
PY
)" 2>/dev/null || LIVE=""
if [[ -n "${LIVE:-}" && -f "$LIVE" ]]; then
  sudo -n cp -a "$LIVE" "$BACKUP/live-bench_brake_link.py"
  sudo -n install -m 644 "$PAYLOAD/production_stop/bench_brake_link.py" "$LIVE"
fi

# Restart HMI only (HOLD path); no brake RELEASE.
sudo -n systemctl restart ugv-hmi
sudo -n systemctl is-active ugv-hmi
echo "Owner+HMI installed. Backup: $BACKUP"
echo "NEXT: upload Lua with web-direct-lua-install.py (separate OK). No RELEASE performed."
