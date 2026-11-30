#!/bin/bash
# Install HMI GO/СТАРТ banner + Owner GO gate. No Lua/ELRS/timer changes.
# Run ONLY after explicit operator approval. No physical RELEASE.
set -euo pipefail
HERE=/home/ugvs2/day30-web-hmi-go-banner
STAMP=/var/lib/ugv-day30-4e59f5a
PAYLOAD=$HERE/patches/web-hmi-go-banner/payload
BACKUP=$STAMP/web-hmi-go-banner-backup-$(date -u +%Y%m%dT%H%M%SZ)
BUST=day30-hmi-go-banner
HMI_JS=/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
HMI_TB=/opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py
HMI_PHASE=/opt/ugv-disarm/package/auth/web_hmi/brake_test_phase.py
OWNER_O=$STAMP/payload/production_stop/owner_bridge.py
OWNER_PHASE=$STAMP/payload/production_stop/brake_test_phase.py
REC_A=/home/ugvs2/day30-web-ready-fix/web_no_elrs_physical_cycle.py
REC_B=/home/ugvs2/day30-web-release-15s/web_no_elrs_physical_cycle.py
REC_DIR_A=/home/ugvs2/day30-web-ready-fix
INDEX=/opt/ugv-disarm/package/auth/web_hmi/templates/index.html

echo "REFUSING automatic run — invoke explicitly after approval:"
echo "  sudo -n bash $HERE/install-web-hmi-go-banner.sh --apply"
[[ "${1:-}" == "--apply" ]] || exit 2

command -v node >/dev/null || { echo "node required for JS syntax gate"; exit 3; }
[[ -f $PAYLOAD/frontend/brakes.js ]] || { echo "missing brakes.js"; exit 4; }
[[ -f $PAYLOAD/production_stop/brake_test_phase.py ]] || { echo "missing brake_test_phase.py"; exit 4; }
[[ -f $PAYLOAD/production_stop/owner_bridge.py ]] || { echo "missing owner_bridge.py"; exit 4; }

echo "node --check $PAYLOAD/frontend/brakes.js"
node --check "$PAYLOAD/frontend/brakes.js"
for f in /opt/ugv-disarm/package/auth/web_hmi/static/account.js \
         /opt/ugv-disarm/package/auth/web_hmi/static/app.js \
         /opt/ugv-disarm/package/auth/web_hmi/static/disarm.js; do
  [[ -f $f ]] || continue
  echo "node --check $f"
  node --check "$f"
done

mkdir -p "$BACKUP"
cp -a -- "$OWNER_O" "$HMI_JS" "$HMI_TB" "$BACKUP/" 2>/dev/null || true
[[ -f $OWNER_PHASE ]] && cp -a -- "$OWNER_PHASE" "$BACKUP/" || true
[[ -f $HMI_PHASE ]] && cp -a -- "$HMI_PHASE" "$BACKUP/hmi-brake_test_phase.py" || true
[[ -f $REC_A ]] && cp -a -- "$REC_A" "$BACKUP/web_no_elrs_physical_cycle.py"
[[ -f $INDEX ]] && cp -a -- "$INDEX" "$BACKUP/index.html"

install -m 644 -o root -g root "$PAYLOAD/production_stop/brake_test_phase.py" "$OWNER_PHASE"
install -m 644 -o root -g root "$PAYLOAD/production_stop/owner_bridge.py" "$OWNER_O"
install -m 644 -o root -g root "$PAYLOAD/frontend/brake_test_phase.py" "$HMI_PHASE"
install -m 644 -o root -g root "$PAYLOAD/frontend/telemetry_bridge.py" "$HMI_TB"
install -m 644 -o root -g root "$PAYLOAD/frontend/brakes.js" "$HMI_JS"
node --check "$HMI_JS"

install -m 644 -o ugvs2 -g ugvs2 "$PAYLOAD/brake_test_phase.py" "$REC_DIR_A/brake_test_phase.py"
install -m 644 -o ugvs2 -g ugvs2 "$PAYLOAD/web_no_elrs_physical_cycle.py" "$REC_A"
if [[ -f $REC_B ]]; then
  install -m 644 -o ugvs2 -g ugvs2 "$PAYLOAD/brake_test_phase.py" "$(dirname "$REC_B")/brake_test_phase.py"
  install -m 644 -o ugvs2 -g ugvs2 "$PAYLOAD/web_no_elrs_physical_cycle.py" "$REC_B"
fi

if [[ -f $INDEX ]]; then
  sed -i "s/brakes\\.js?v=[^\"]*/brakes.js?v=${BUST}/" "$INDEX" || true
fi

# Clear any stale armed test phase from previous aborted runs.
rm -f /run/ugv-day30-brake-test.json /run/ugv-day30-brake-test.armed || true

systemctl restart ugv-hmi
sleep 2
systemctl is-active --quiet ugv-hmi
systemctl is-active --quiet ugv-hmi-auth

echo "INSTALLED backup=$BACKUP bust=$BUST"
sha256sum "$OWNER_O" "$OWNER_PHASE" "$HMI_JS" "$HMI_TB" "$HMI_PHASE" "$REC_A"
head -n1 "$HMI_JS"
grep -n "brakes.js?v=" "$INDEX" | head -1
