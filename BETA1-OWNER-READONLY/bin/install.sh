#!/bin/bash
# Staging-only installer for the physical Owner read-only adapter.
# Does not start services, does not touch ugv-hmi, nginx 443, or serial Owner.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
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
  echo "REFUSE_APPLY: physical read-only install requires a separate owner admission." >&2
  echo "This package must not be installed on Raspberry Pi in the current window." >&2
  exit 2
fi

if [[ -z "$STAGING" ]]; then
  echo "VERIFY_ONLY LIVE_READONLY adapter. No files copied."
  python3 -m py_compile "$HERE"/owner_readonly/*.py
  echo "PACKAGE_OK"
  exit 0
fi

STAGING="$(realpath -m -- "$STAGING")"
if [[ "$STAGING" == "/" ]] || { [[ -e "$STAGING" ]] && { [[ ! -d "$STAGING" ]] || [[ -n "$(ls -A -- "$STAGING")" ]]; }; }; then
  echo "REFUSE_STAGING: use a new or empty directory" >&2
  exit 2
fi
mkdir -p "$STAGING"
cp -a "$HERE/." "$STAGING/"
echo "STAGING_OK $STAGING"
