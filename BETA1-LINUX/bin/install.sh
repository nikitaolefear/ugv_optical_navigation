#!/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

APPLY=0
STAGING=""
ENABLE_UNITS=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --staging) STAGING="$2"; shift ;;
    --enable-units) ENABLE_UNITS=1 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

if [[ "$ENABLE_UNITS" -eq 1 ]]; then
  echo "REFUSE_ENABLE: units stay disabled until a separate controlled start window." >&2
  exit 2
fi

if [[ "$APPLY" -eq 1 && "$(uname -s)" != "Linux" ]]; then
  echo "REFUSE: --apply is Linux-only" >&2
  exit 2
fi
if [[ "$APPLY" -eq 1 && -z "$STAGING" && ! -f /etc/ugv-beta1/CONTROLLED-INSTALL-ADMITTED ]]; then
  echo "REFUSE: controlled Pi install requires /etc/ugv-beta1/CONTROLLED-INSTALL-ADMITTED" >&2
  echo "This preparation run must not install onto a real RPi5." >&2
  exit 2
fi

if [[ -n "$STAGING" ]]; then
  STAGING="$(realpath -m -- "$STAGING")"
  if [[ "$STAGING" == "/" ]] || { [[ -e "$STAGING" ]] && { [[ ! -d "$STAGING" ]] || [[ -n "$(ls -A -- "$STAGING")" ]]; }; }; then
    echo "REFUSE_STAGING: use a new or empty staging directory" >&2
    exit 2
  fi
  PREFIX="$STAGING/opt/ugv-beta1"
else
  PREFIX="/opt/ugv-beta1"
fi
ETC="${STAGING:+$STAGING/etc/ugv-beta1}"
ETC="${ETC:-/etc/ugv-beta1}"
VAR="${STAGING:+$STAGING/var/lib/ugv-beta1}"
VAR="${VAR:-/var/lib/ugv-beta1}"
UNITDIR="${STAGING:+$STAGING/etc/systemd/system}"
UNITDIR="${UNITDIR:-/etc/systemd/system}"
NGINXDIR="${STAGING:+$STAGING/etc/nginx/sites-available}"
NGINXDIR="${NGINXDIR:-/etc/nginx/sites-available}"

echo "INSTALL_PREFIX $PREFIX"
echo "PROFILE DEMO"
echo "LIVE forbidden"
echo "Existing ugv-hmi / serial Owner services are not modified."

if [[ "$APPLY" -eq 0 && -z "$STAGING" ]]; then
  echo "DRY_RUN no files written. Use --staging DIR for offline layout or --apply after admission."
  exit 0
fi

# Verify and stage ONLY the checksum-locked release before modifying any destination.
PAYLOAD="$(mktemp -d)"
trap 'rm -rf "$PAYLOAD"' EXIT
python3 "$HERE/build-package.py" --directory "$PAYLOAD"
mkdir -p "$PREFIX" "$ETC" "$VAR/backend-data" "$UNITDIR" "$NGINXDIR"
for tree in BETA1-LINUX BETA1-SIMULATOR hmi/beta1-frontend deploy_snapshot_20261116/hmi/web_hmi/beta1; do
  mkdir -p "$PREFIX/$(dirname "$tree")"
  rm -rf "$PREFIX/$tree"
  cp -a "$PAYLOAD/$tree" "$PREFIX/$tree"
done
install -m 0644 "$PAYLOAD/DEPLOY-RPI5.md" "$PREFIX/DEPLOY-RPI5.md"

install -m 0644 "$PAYLOAD/BETA1-LINUX/config/demo.env.example" "$ETC/demo.env"
if [[ -z "$STAGING" ]]; then
  sed -i "s|^UGV_BETA1_ROOT=.*|UGV_BETA1_ROOT=$PREFIX|" "$ETC/demo.env"
fi
if [[ ! -f "$ETC/tokens.env" ]]; then
  python3 "$PAYLOAD/BETA1-LINUX/bin/generate_tokens.py" "$ETC/tokens.env"
fi
# Split role files. Frontend receives operator and engineer tokens in process
# environment only. Simulator token stays with the isolated Owner.
python3 - "$ETC/tokens.env" "$ETC/operator.env" "$ETC/engineer.env" "$ETC/simulator.env" <<'PY'
import sys
from pathlib import Path
src, operator_path, engineer_path, simulator_path = map(Path, sys.argv[1:])
vals = {}
for line in src.read_text(encoding="utf-8").splitlines():
    if "=" in line:
        k, v = line.split("=", 1)
        vals[k] = v
operator_path.write_text("BETA_OPERATOR=" + vals["BETA_OPERATOR"] + "\n", encoding="utf-8")
engineer_path.write_text("BETA_ENGINEER=" + vals["BETA_ENGINEER"] + "\n", encoding="utf-8")
simulator_path.write_text("BETA_SIMULATOR=" + vals["BETA_SIMULATOR"] + "\n", encoding="utf-8")
operator_path.chmod(0o600)
engineer_path.chmod(0o600)
simulator_path.chmod(0o600)
src.chmod(0o600)
PY

install -m 0644 "$PAYLOAD/BETA1-LINUX/systemd/ugv-beta1-backend.service" "$UNITDIR/"
install -m 0644 "$PAYLOAD/BETA1-LINUX/systemd/ugv-beta1-frontend.service" "$UNITDIR/"
install -m 0644 "$PAYLOAD/BETA1-LINUX/systemd/ugv-beta1-simulator-owner.service" "$UNITDIR/"
install -m 0644 "$PAYLOAD/BETA1-LINUX/systemd/ugv-beta1-demo.target" "$UNITDIR/"
install -m 0644 "$PAYLOAD/BETA1-LINUX/nginx/ugv-beta1-demo.conf.example" "$NGINXDIR/ugv-beta1-demo.conf"

if [[ -z "$STAGING" ]]; then
  if ! id ugvbeta1 >/dev/null 2>&1; then
    useradd --system --home /var/lib/ugv-beta1 --shell /usr/sbin/nologin ugvbeta1
  fi
  chown -R ugvbeta1:ugvbeta1 "$VAR"
  chown root:ugvbeta1 "$ETC/tokens.env" "$ETC/operator.env" "$ETC/engineer.env" "$ETC/simulator.env" "$ETC/demo.env"
  chmod 0640 "$ETC/demo.env" "$ETC/tokens.env" "$ETC/operator.env" "$ETC/engineer.env" "$ETC/simulator.env"
  python3 -m venv "$PREFIX/BETA1-LINUX/.venv"
  "$PREFIX/BETA1-LINUX/.venv/bin/pip" install -r "$PREFIX/BETA1-LINUX/requirements.txt"
  systemctl daemon-reload
fi

echo "INSTALL_OK units copied, not started, nginx not reloaded, LIVE not activated"
