(
set -euo pipefail
read -r -p 'ROOT from original window: ' R
[[ "$R" =~ ^/var/tmp/ugv-stage-b-root\.[a-zA-Z0-9]+$ ]]
sudo cat "$R/phase"
sudo systemctl list-jobs
sudo systemctl show ugv-hmi.service ugv-hmi-auth.service ugv-command-gateway.service \
  -p ActiveState -p MainPID -p NRestarts
processes=$(sudo ps -eo pid,ppid,stat,comm,args)
matches=$(printf '%s\n' "$processes" |
    awk '$4 ~ /^(bash|python(3([.][0-9]+)?)?)$/ && $0 ~ /window[.]sh|bundle[.]py/ {print}')
if test -n "$matches"; then
  printf '%s\n' "$matches" >&2
  printf 'Orchestration or installer still running. Inspect and wait.\n' >&2
  exit 1
fi
sudo journalctl -b -u ugv-hmi -u ugv-hmi-auth -u ugv-command-gateway -n 100 --no-pager
read -r -p 'Original job ended, no pending service jobs, protections and rollback admission confirmed (CONTINUE): ' decision
test "$decision" = CONTINUE
sudo /bin/bash "$R/window.sh" "$R" recover
)
