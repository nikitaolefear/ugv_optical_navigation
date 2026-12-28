#!/bin/bash
set -euo pipefail
test "$(id -un)" = ugvbeta1
test -f /run/ugv-disarm-policy/inhibit
root=/opt/ugv-beta1
python="$root/BETA1-LINUX/.venv/bin/python"
set -a
source /etc/ugv-beta1/tokens.env
set +a
export UGV_BETA1_PROFILE=LIVE_READONLY UGV_BETA1_TRANSPORT=LIVE_READONLY UGV_BETA1_LIVE=0
export BETA1_BIND=127.0.0.1 BETA1_BACKEND_PORT=5052
export BETA1_BACKEND_URL=http://127.0.0.1:5052/api/beta1
export BETA1_DATA=/var/lib/ugv-beta1/live-readonly/backend-data
export PYTHONPATH="$root/BETA1-OWNER-READONLY"
cd "$root"
mkdir -p "$BETA1_DATA"
exec 9>"$BETA1_DATA/launcher.lock"
flock -n 9
"$python" -c 'import socket; sockets=[socket.socket() for _ in range(2)]; [s.bind(("127.0.0.1", p)) for s,p in zip(sockets,(5052,8766))]'
children=()
cleanup() {
    if (("${#children[@]}")); then
        kill "${children[@]}" 2>/dev/null || true
        wait "${children[@]}" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
"$python" -m owner_readonly.start_backend &
children+=("$!")
"$python" -m owner_readonly.start_adapter &
children+=("$!")
env -u BETA_SIMULATOR "$python" "$root/hmi/beta1-frontend/serve.py"     --host 127.0.0.1 --port 8766 --backend-port 5052 &
children+=("$!")
wait -n "${children[@]}"
