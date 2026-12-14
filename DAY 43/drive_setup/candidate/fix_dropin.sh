#!/bin/bash
set -euo pipefail
install -o root -g root -m 0644 /tmp/day43-bench-deploy/zzzzz-day43-bench-service.conf /etc/systemd/system/ugv-hmi.service.d/zzzzz-day43-bench-service.conf
systemctl daemon-reload
systemctl restart ugv-hmi.service
sleep 3
systemctl is-active ugv-hmi.service
systemctl show ugv-hmi.service -p MainPID --value
journalctl -u ugv-hmi.service -n 30 --no-pager
