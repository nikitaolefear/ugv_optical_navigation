#!/bin/bash
# Install fixed brakes.js (+ brake-diag). No Owner/Lua/ELRS changes.
# Run ONLY after explicit operator approval.
set -euo pipefail
HERE=/home/ugvs2/day30-web-hmi-timing-1827
HMI_JS=/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
INDEX=/opt/ugv-disarm/package/auth/web_hmi/templates/index.html
STAMP=/var/lib/ugv-day30-4e59f5a
BACKUP=$STAMP/brakes-js-strict-fix-backup-$(date -u +%Y%m%dT%H%M%SZ)
BUST=day30-hmi-timing-1827-strict-fix
SRC=$HERE/patches/web-hmi-timing-1827/payload/frontend/brakes.js

echo "REFUSING automatic run — invoke explicitly after approval:"
echo "  sudo -n bash $HERE/install-brakes-js-strict-fix.sh --apply"
[[ "${1:-}" == "--apply" ]] || exit 2
[[ -f $SRC ]] || { echo "missing $SRC"; exit 4; }
command -v node >/dev/null || { echo "node required for JS syntax gate"; exit 3; }

# Mandatory syntax gate: payload JS + existing HMI static companions
check_js() {
  local f=$1
  echo "node --check $f"
  node --check "$f"
}
check_js "$SRC"
for f in /opt/ugv-disarm/package/auth/web_hmi/static/account.js \
         /opt/ugv-disarm/package/auth/web_hmi/static/app.js \
         /opt/ugv-disarm/package/auth/web_hmi/static/disarm.js; do
  [[ -f $f ]] || continue
  check_js "$f"
done

mkdir -p "$BACKUP"
cp -a -- "$HMI_JS" "$BACKUP/"
[[ -f $INDEX ]] && cp -a -- "$INDEX" "$BACKUP/"

install -m 644 -o root -g root "$SRC" "$HMI_JS"
check_js "$HMI_JS"
if [[ -f $INDEX ]]; then
  sed -i "s/brakes\\.js?v=[^\"]*/brakes.js?v=${BUST}/" "$INDEX" || true
fi

systemctl restart ugv-hmi-auth
sleep 2
systemctl is-active --quiet ugv-hmi-auth
systemctl is-active --quiet ugv-hmi

echo "INSTALLED backup=$BACKUP bust=$BUST"
sha256sum "$HMI_JS"
head -n 1 "$HMI_JS"
grep -n "brakes.js?v=" "$INDEX" | head -1
