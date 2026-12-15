#!/bin/bash
set -euo pipefail
grep -n 'release_ok = last_permit\|MOTORTEST temporarily\|or arming:is_armed()' /tmp/day44-mt-journal/ugv_brake_mt_release.lua | head -20
sudo -n /opt/ugv-disarm/venv-owner/bin/python /tmp/day44-mt-journal/install_lua_arm_mt_fix.py
