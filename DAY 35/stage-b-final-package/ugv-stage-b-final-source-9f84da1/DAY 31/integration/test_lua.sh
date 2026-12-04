#!/usr/bin/env bash
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
assets="$repo/DAY 31/patches/web-manual-service/payload/pixhawk"
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir "$stage/pixhawk"
cp "$assets/"{ugv_brake,web_manual_command,test_web_manual}.lua "$stage/pixhawk/"
cp "$repo/DAY 31/rc_arbiter.lua" "$stage/pixhawk/"
cp "$repo/DAY 30/pixhawk/"{run_lua_test.py,test_ugv_brake.lua} "$stage/pixhawk/"
python3 "$stage/pixhawk/run_lua_test.py"
cp "$stage/pixhawk/test_web_manual.lua" "$stage/pixhawk/test_ugv_brake.lua"
python3 "$stage/pixhawk/run_lua_test.py"
