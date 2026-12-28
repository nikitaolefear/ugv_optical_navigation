#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="$(cd "$ROOT/.." && pwd)"
export PYTHONPATH="$REPO/BETA1-OWNER-READONLY:$REPO/deploy_snapshot_20261116/hmi/web_hmi"
python3 -m unittest discover -s "$REPO/BETA1-OWNER-READONLY/tests" -v
python3 -m unittest beta1.test_api beta1.test_telemetry_status beta1.test_live_readonly -v
python3 "$ROOT/bin/check_e2e.py"
