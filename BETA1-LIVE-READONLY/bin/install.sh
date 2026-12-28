#!/bin/bash
# Staging-only installer for the integrated LIVE_READONLY package.
# Does not start services, does not touch ugv-hmi, nginx 443, DEMO installer, or serial Owner.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
APPLY=0
STAGING=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --staging) STAGING="$2"; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done

if [[ "$APPLY" -eq 1 ]]; then
  echo "REFUSE_APPLY: LIVE_READONLY install requires a separate owner admission." >&2
  echo "This package must not be installed on Raspberry Pi in the current window." >&2
  exit 2
fi

if [[ -z "$STAGING" ]]; then
  echo "VERIFY_ONLY LIVE_READONLY integration. No files copied."
  python3 -m py_compile "$REPO/hmi/beta1-frontend/serve.py"
  python3 -m py_compile "$REPO/BETA1-OWNER-READONLY"/owner_readonly/*.py
  python3 -m py_compile "$HERE/bin/check_e2e.py"
  test -f "$REPO/BETA1-INSTALLER/INSTALLER-SHA256.txt"
  echo "PACKAGE_OK"
  exit 0
fi

STAGING="$(realpath -m -- "$STAGING")"
if [[ "$STAGING" == "/" ]] || { [[ -e "$STAGING" ]] && { [[ ! -d "$STAGING" ]] || [[ -n "$(ls -A -- "$STAGING")" ]]; }; }; then
  echo "REFUSE_STAGING: use a new or empty directory" >&2
  exit 2
fi
mkdir -p "$STAGING/hmi" "$STAGING/BETA1-OWNER-READONLY" "$STAGING/deploy_snapshot_20261116/hmi/web_hmi"
cp -a "$HERE/." "$STAGING/"
cp -a "$REPO/hmi/beta1-frontend" "$STAGING/hmi/"
cp -a "$REPO/BETA1-OWNER-READONLY/." "$STAGING/BETA1-OWNER-READONLY/"
cp -a "$REPO/deploy_snapshot_20261116/hmi/web_hmi/beta1" "$STAGING/deploy_snapshot_20261116/hmi/web_hmi/"
echo "STAGING_OK $STAGING"
