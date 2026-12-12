#!/bin/bash
set -eu
ROOT="/mnt/c/Users/user/UGV-Day30/day41-stage-d613/DAY 41/stage-d613/startup"
STATE="$(mktemp -d)"
cd "$ROOT"
env -i PATH="$PATH" HOME="$STATE" UGV_HMI_STATE_DIR="$STATE" \
  PYTHONPATH="/mnt/c/Users/user/UGV-Day30/venv/Lib/site-packages" \
  python3 -IB -c 'import sys; sys.path[:0]=["frontend","frontend/auth/web_hmi"]; import app; created=app.create_app(); print("CREATE_APP", "ok"); print("MISSION_ROUTE", any(rule.rule=="/api/mission/status" for rule in created.url_map.iter_rules()))'
