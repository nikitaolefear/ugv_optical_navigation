#!/bin/bash
# Physical WEB cycle GO=19:56:00 Kyiv / epoch 1796061360. HMI GO banner. No code changes.
set -euo pipefail
GO=1796061360
PY=/opt/ugv-disarm/venv-owner/bin/python
ROOT=/home/ugvs2/day30-web-ready-fix
LOGDIR=/home/ugvs2/day30-web-physical-1956
mkdir -p "$LOGDIR"
chmod 755 "$LOGDIR"

echo "LAUNCH cycle $GO at $(date -Is)"
echo "pre_now=$(date +%s) remain=$((GO - $(date +%s)))"
cd "$ROOT"

pkill -f 'day30-web-physical-1956/journals-follow' 2>/dev/null || true
journalctl -u ugv-hmi -u ugv-hmi-auth -u ugv-command-gateway -f -n 0 >"$LOGDIR/journals-follow.log" 2>&1 &
JPID=$!
echo "journal_pid=$JPID"

"$PY" - <<'PY' >"$LOGDIR/preflight.json"
import json, urllib.request, time, os
def api(port, ep):
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{ep}', timeout=2) as r:
        return json.load(r)
diag = api(8084, 'owner-diagnostics')
stop = api(8084, 'production-stop')
tel = api(8082, 'telemetry')
b = diag['brake_pwm']
phase = None
try:
    with open('/run/ugv-day30-brake-test.json') as f:
        phase = json.load(f)
except OSError:
    pass
out = {
  'unix': time.time(),
  'inhibit': os.path.exists('/run/ugv-disarm-policy/inhibit'),
  'servo5': b.get('servo5_raw_us'), 'servo6': b.get('servo6_raw_us'),
  'servo_state': b.get('servo_state'), 'brake_command': b.get('brake_command'),
  'stop_latch': stop.get('stop_latch'), 'movement_allowed': stop.get('movement_allowed'),
  'brake_release': stop.get('brake_release'), 'brake_fault': stop.get('brake_fault'),
  'web_brake': stop.get('web_brake'),
  'armed': tel.get('armed'), 'flight_mode': tel.get('flight_mode'),
  'connection': tel.get('connection'),
  'brake_test_phase': phase,
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY
echo "preflight written"

echo "=== PREPARE ==="
sudo -n "$PY" -I "$ROOT/web_no_elrs_physical_cycle.py" prepare | tee "$LOGDIR/prepare.out"
echo "state=$(cat /run/ugv-day30-web-direct-cycle 2>/dev/null || true)"

remain=$((GO - $(date +%s)))
echo "after_prepare remain=$remain"
if (( remain < 22 )); then
  echo "ABORT: insufficient time before GO ($remain s)"
  kill $JPID 2>/dev/null || true
  exit 2
fi

echo "=== CYCLE ==="
set +e
sudo -n "$PY" -I "$ROOT/web_no_elrs_physical_cycle.py" cycle "$GO" 2>&1 | tee "$LOGDIR/cycle.out"
CYCLE_RC=${PIPESTATUS[0]}
set -e
echo "cycle_rc=$CYCLE_RC"

sleep 1
kill $JPID 2>/dev/null || true
wait $JPID 2>/dev/null || true

"$PY" - <<'PY' >"$LOGDIR/postflight.json"
import json, urllib.request, time, os
def api(port, ep):
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/{ep}', timeout=2) as r:
        return json.load(r)
diag = api(8084, 'owner-diagnostics')
stop = api(8084, 'production-stop')
tel = api(8082, 'telemetry')
b = diag['brake_pwm']
status = None
try:
    status = open('/run/ugv-day30-web-direct-cycle').read()
except OSError:
    pass
phase = None
try:
    with open('/run/ugv-day30-brake-test.json') as f:
        phase = json.load(f)
except OSError:
    pass
out = {
  'unix': time.time(),
  'inhibit': os.path.exists('/run/ugv-disarm-policy/inhibit'),
  'servo5': b.get('servo5_raw_us'), 'servo6': b.get('servo6_raw_us'),
  'servo_state': b.get('servo_state'), 'brake_command': b.get('brake_command'),
  'stop_latch': stop.get('stop_latch'), 'movement_allowed': stop.get('movement_allowed'),
  'brake_release': stop.get('brake_release'), 'brake_fault': stop.get('brake_fault'),
  'web_brake': stop.get('web_brake'),
  'armed': tel.get('armed'), 'flight_mode': tel.get('flight_mode'),
  'connection': tel.get('connection'),
  'status_file': status,
  'brake_test_phase': phase,
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY

if [[ -f /run/ugv-day30-web-no-elrs-pwm-$GO.jsonl ]]; then
  cp -a "/run/ugv-day30-web-no-elrs-pwm-$GO.jsonl" "$LOGDIR/"
  chmod a+r "$LOGDIR/ugv-day30-web-no-elrs-pwm-$GO.jsonl" || true
fi
journalctl -u ugv-hmi -u ugv-hmi-auth -u ugv-command-gateway --since '8 min ago' --no-pager >"$LOGDIR/journals-window.log" || true

echo "=== DONE ==="
ls -la "$LOGDIR"
cat /run/ugv-day30-web-direct-cycle 2>/dev/null || true
exit "$CYCLE_RC"
