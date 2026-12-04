#!/usr/bin/env bash
set -euo pipefail
repo=$(git rev-parse --show-toplevel)
assets="$repo/DAY 31/rc-integration"
cursor=89236877bc551158c148d45a5d396b833081cd5b
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT

mkdir -p "$stage/DAY 30/pixhawk"
for name in ugv_brake.lua test_ugv_brake.lua run_lua_test.py; do
    git -C "$repo" show "$cursor:DAY 30/pixhawk/$name" > "$stage/DAY 30/pixhawk/$name"
done
(
    cd "$stage"
    git apply --check "$assets/ugv-brake-cursor.patch"
    git apply "$assets/ugv-brake-cursor.patch"
)
pixhawk="$stage/DAY 30/pixhawk"
python3 "$pixhawk/run_lua_test.py"
cp "$repo/DAY 31/"{rc_input,rc_arbiter}.lua "$assets/"{ugv_rc_bench,test_bench}.lua "$pixhawk"
cat > "$pixhawk/test_ugv_brake.lua" <<'LUA'
package.path = "./pixhawk/?.lua;" .. package.path
arg = {"pixhawk/ugv_brake.lua"}
dofile("pixhawk/test_bench.lua")
LUA
python3 "$pixhawk/run_lua_test.py"
