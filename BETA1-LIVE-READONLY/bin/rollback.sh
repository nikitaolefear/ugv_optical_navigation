#!/bin/bash
# Rollback helper for a future admitted LIVE_READONLY install. Current window: no Pi changes.
set -euo pipefail
if [[ "${1:-}" != "--local-runtime" ]]; then
  echo "REFUSE_ROLLBACK: Pi rollback is blocked until a separate admission." >&2
  echo "For a local run, stop frontend/adapter/backend processes and delete runtime/." >&2
  exit 2
fi
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
rm -rf "$ROOT/runtime"
echo "LOCAL_RUNTIME_CLEARED"
