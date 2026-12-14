#!/bin/bash
set -euo pipefail
# Remove DAY43 isolated service drop-in; restore prior HOLD-only Owner via remaining drop-ins.
rm -f /etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf
systemctl daemon-reload
systemctl restart ugv-hmi.service
sleep 3
systemctl is-active ugv-hmi.service
systemctl show ugv-hmi.service -p MainPID --value
pgrep -af stop_latch_test.hold_runner | head -3
