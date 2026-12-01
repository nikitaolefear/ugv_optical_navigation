#!/bin/bash
# Live install — run ONLY after explicit operator approval. No physical RELEASE.
set -euo pipefail
HERE=/home/ugvs2/day30-web-hmi-timing-1827
STAMP=/var/lib/ugv-day30-4e59f5a
PAYLOAD=$HERE/patches/web-hmi-timing-1827/payload
BACKUP=$STAMP/web-hmi-timing-1827-backup-$(date -u +%Y%m%dT%H%M%SZ)
HMI_JS=/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
HMI_TB=/opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py
OWNER_B=$STAMP/payload/production_stop/bench_brake_link.py
OWNER_O=$STAMP/payload/production_stop/owner_bridge.py
REC_A=/home/ugvs2/day30-web-ready-fix/web_no_elrs_physical_cycle.py
REC_B=/home/ugvs2/day30-web-release-15s/web_no_elrs_physical_cycle.py

echo "REFUSING automatic run — invoke explicitly after approval:"
echo "  sudo -n bash $HERE/install-web-hmi-timing-1827.sh --apply"
[[ "${1:-}" == "--apply" ]] || exit 2

# Mandatory JS syntax gate before any HMI static install
command -v node >/dev/null || { echo "node required for JS syntax gate"; exit 3; }
node --check "$PAYLOAD/frontend/brakes.js"
[[ -f $PAYLOAD/frontend/telemetry_bridge.py ]] || true
for f in "$PAYLOAD/frontend"/*.js; do
  [[ -f $f ]] || continue
  echo "node --check $f"
  node --check "$f"
done

mkdir -p "$BACKUP"
cp -a -- "$OWNER_B" "$OWNER_O" "$HMI_JS" "$HMI_TB" "$BACKUP/"
[[ -f $REC_A ]] && cp -a -- "$REC_A" "$BACKUP/web_no_elrs_physical_cycle.py"
[[ -f $REC_B ]] && cp -a -- "$REC_B" "$BACKUP/web_no_elrs_physical_cycle-15s.py"

install -m 644 -o root -g root "$PAYLOAD/production_stop/bench_brake_link.py" "$OWNER_B"
install -m 644 -o root -g root "$PAYLOAD/production_stop/owner_bridge.py" "$OWNER_O"
install -m 644 -o root -g root "$PAYLOAD/frontend/brakes.js" "$HMI_JS"
install -m 644 -o root -g root "$PAYLOAD/frontend/telemetry_bridge.py" "$HMI_TB"
install -m 644 -o ugvs2 -g ugvs2 "$PAYLOAD/web_no_elrs_physical_cycle.py" "$REC_A"
[[ -f $REC_B ]] && install -m 644 -o ugvs2 -g ugvs2 "$PAYLOAD/web_no_elrs_physical_cycle.py" "$REC_B"

# Cache-bust brakes.js in index if present
INDEX=/opt/ugv-disarm/package/auth/web_hmi/templates/index.html
if [[ -f $INDEX ]]; then
  cp -a -- "$INDEX" "$BACKUP/index.html"
  sed -i 's/brakes\.js?v=[^"]*/brakes.js?v=day30-hmi-timing-1827/' "$INDEX" || true
fi

systemctl restart ugv-hmi
sleep 2
systemctl is-active --quiet ugv-hmi
echo "INSTALLED backup=$BACKUP"
sha256sum "$OWNER_B" "$OWNER_O" "$HMI_JS" "$HMI_TB" "$REC_A"
