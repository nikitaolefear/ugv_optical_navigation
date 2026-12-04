#!/bin/bash
set -Eeuo pipefail

if (( EUID != 0 )); then
    printf '%s\n' 'Запустіть через sudo.' >&2
    exit 1
fi

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
frontend=/opt/ugv-disarm/package
owner=/var/lib/ugv-day30-4e59f5a/payload
inhibit=/run/ugv-disarm-policy/inhibit
backup=/var/lib/ugv-day30-4e59f5a/web-direct-backup
units=(ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service)
files=(
    frontend/auth/web_hmi/app.py
    frontend/auth/web_hmi/static/brakes.js
    frontend/auth/web_hmi/telemetry_bridge.py
    frontend/auth/web_hmi/templates/index.html
    frontend/disarm_control/ipc.py
    owner/disarm_control/ipc.py
    owner/owner/stop_latch_test/hold_runner.py
    owner/production_stop/bench_brake_link.py
    owner/production_stop/brake_link.py
    owner/production_stop/owner_bridge.py
)

exec 9>/run/ugv-day30-4e59f5a.lock
flock -n 9
test -f "$inhibit"

live_path() {
    case "$1" in
        frontend/*) printf '%s/%s\n' "$frontend" "${1#frontend/}" ;;
        owner/*) printf '%s/%s\n' "$owner" "${1#owner/}" ;;
        *) return 1 ;;
    esac
}

stop_services() {
    systemctl stop "${units[@]}" || return
    # systemd stops Owner first on restart. Remove only a verified stale socket.
    /usr/bin/python3 - <<'PY'
import errno
from pathlib import Path
import socket
import stat

path = Path('/run/ugv-pixhawk-control/backend.sock')
try:
    info = path.lstat()
except FileNotFoundError:
    raise SystemExit(0)
if not stat.S_ISSOCK(info.st_mode):
    raise SystemExit('Unexpected Owner socket path')
with socket.socket(socket.AF_UNIX) as client:
    client.settimeout(1)
    if client.connect_ex(str(path)) != errno.ECONNREFUSED:
        raise SystemExit('Owner socket still in use or unreachable')
if path.lstat().st_ino != info.st_ino:
    raise SystemExit('Owner socket changed')
path.unlink()
PY
}

start_services() {
    systemctl start ugv-hmi.service || return
    systemctl start ugv-command-gateway.service ugv-hmi-auth.service || return
}

change_lua() {
    /opt/ugv-disarm/venv-owner/bin/python -I "$here/web-direct-lua-install.py" "$1" "$backup" "$here/pixhawk/ugv_brake.lua"
}

restore_files() {
    local file target temporary
    for file in "${files[@]}"; do
        target=$(live_path "$file") || return
        if [[ -f "$backup/original/$file" ]]; then
            temporary=$(mktemp -- "$target.rollback.XXXXXX") || return
            cp -a -- "$backup/original/$file" "$temporary" || return
            mv -fT -- "$temporary" "$target" || return
        else
            rm -f -- "$target" || return
        fi
    done
}

verify_owner() {
    /usr/bin/python3 - "$1" <<'PY'
import json
import sys
import urllib.request

def read(port, route):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f'http://127.0.0.1:{port}/api/{route}', timeout=1) as response:
        return json.load(response)

try:
    t = read(8082, 'telemetry')
    stop = read(8084, 'production-stop')
    pwm = read(8084, 'owner-diagnostics')['brake_pwm']
    good = (t['armed'] == {'state': 'FRESH', 'value': 'DISARMED'}
            and t['flight_mode']['state'] == 'FRESH'
            and t['flight_mode']['value']['custom_mode'] == 4
            and stop['stop_latch'] is True and stop['movement_allowed'] is False
            and stop['traction_readiness']['ready'] is False
            and pwm['servo_state'] == 'FRESH'
            and (pwm['servo5_raw_us'], pwm['servo6_raw_us']) == (999, 999))
    if sys.argv[1] == 'patched':
        good = good and stop.get('web_brake') == {
            'mode': 'INACTIVE', 'release_blocker': 'BRAKE_SERVICE_REQUIRED', 'apply_available': True,
        }
except (OSError, KeyError, ValueError, TypeError):
    good = False
raise SystemExit(0 if good else 1)
PY
}

verify_https() {
    local code
    code=$(curl --noproxy '*' --cacert /home/ugvs2/ugv-ca.crt --max-time 2 -sS         -o /dev/null -w '%{http_code}' 'https://192.168.110.59/login') || return
    [[ "$code" == 200 ]] || return
    if [[ "$1" == patched ]]; then
        code=$(curl --noproxy '*' --cacert /home/ugvs2/ugv-ca.crt --max-time 2 -sS             -o /dev/null -w '%{http_code}' 'https://192.168.110.59/api/pixhawk/brakes/status') || return
        [[ "$code" == 401 ]]
    fi
}

wait_services() {
    local attempt
    for attempt in {1..25}; do
        if [[ -f "$inhibit" ]] && systemctl is-active --quiet "${units[0]}" &&
            systemctl is-active --quiet "${units[1]}" && systemctl is-active --quiet "${units[2]}" &&
            verify_owner "$1" && verify_https "$1"; then
            return 0
        fi
        sleep 1
    done
    return 1
}

if [[ "${1:-}" == --rollback && $# == 1 ]]; then
    test -f "$backup/complete"
    stop_services
    restore_files
    change_lua restore
    start_services
    wait_services original
    printf '%s\n' 'Відкат окремого WEB-профілю завершено. Owner у HOLD/DISARMED, SERVO5/6 999/999.'
    exit
fi
test "$#" -eq 0
test ! -e "$backup"
pid=$(systemctl show ugv-hmi.service --property=MainPID --value)
grep -Fxq -- '--brake-hold-only' < <(tr '\0' '\n' < "/proc/$pid/cmdline")
if grep -Fxq -- '--isolated-brake-cycle' < <(tr '\0' '\n' < "/proc/$pid/cmdline"); then
    printf '%s\n' 'Спочатку поверніть Owner у звичайний HOLD-only.' >&2
    exit 1
fi
verify_owner original
verify_https original

staging=$(mktemp -d)
trap 'rm -rf -- "$staging"' EXIT
install -d -m 0700 "$backup/original"
for file in "${files[@]}"; do
    target=$(live_path "$file")
    test ! -L "$target"
    if [[ -f "$target" ]]; then
        mkdir -p -- "$staging/$(dirname "$file")" "$backup/original/$(dirname "$file")"
        cp -a -- "$target" "$staging/$file"
        cp -a -- "$target" "$backup/original/$file"
    fi
done
(cd "$staging" && git apply --check "$here/web-direct.patch" && git apply "$here/web-direct.patch") || {
    rm -rf -- "$backup"
    exit 1
}
touch "$backup/complete"

recover() {
    local code=$?
    trap - ERR INT TERM
    printf '%s\n' 'Помилка встановлення. Відновлюю попередні файли та служби.' >&2
    if stop_services && restore_files && change_lua restore && start_services && wait_services original; then
        printf '%s\n' 'Відкат підтверджено.' >&2
    else
        printf '%s\n' "Відкат не підтверджено. Резерв: $backup" >&2
    fi
    exit "$code"
}
trap recover ERR
trap 'false' INT TERM
stop_services
change_lua install
for file in "${files[@]}"; do
    target=$(live_path "$file")
    temporary=$(mktemp -- "$target.day30.XXXXXX")
    install -m 0644 -- "$staging/$file" "$temporary"
    mv -fT -- "$temporary" "$target"
done
start_services
wait_services patched
trap - ERR INT TERM
printf '%s\n' 'Окремий WEB-профіль встановлено в APPLY-only. HTTPS доступний, Owner у HOLD/DISARMED, SERVO5/6 999/999, RELEASE заблоковано.'
