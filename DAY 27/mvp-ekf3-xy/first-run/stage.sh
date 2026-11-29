#!/usr/bin/env bash
# Build an offline candidate. Never start services or open serial ports.
set -euo pipefail
[[ $# == 2 ]]
bundle=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
base=$1
dest=$2
bash "$bundle/../combined/stage.sh" "$base" "$dest"
(
    cd "$dest"
    sha256sum -c "$bundle/CURSOR-BASE.sha256"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/cursor.patch"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/heartbeat-merge.patch"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/limits-failsafe.patch"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/isolated-auto-phase.patch"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/scenario-2m.patch"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/heartbeat-readiness.patch"
    patch --batch --forward --fuzz=0 -p1 < "$bundle/static-heartbeat-id32.patch"
)
