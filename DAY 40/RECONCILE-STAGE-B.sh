#!/bin/bash
set -Eeuo pipefail
umask 077
R=/var/tmp/ugv-stage-b-root.9dHdTRM6
lock=/run/ugv-stage-b-window/lock
test "$(id -u)" = 0
test "$(stat -c '%u:%a' "$R")" = 0:700
test ! -L "$R"
test ! -L "$(dirname "$lock")"
test "$(stat -c '%u:%a' "$(dirname "$lock")")" = 0:700
test -f "$lock" && test ! -L "$lock"
test "$(stat -c '%u:%a' "$lock")" = 0:600
exec 9<>"$lock"
flock -n 9
test "$(cat /proc/sys/kernel/random/boot_id)" = 405333c7-30c0-45ee-aedb-6fcb3f08fd68
test "$(stat -c '%u:%a' "$R/window.sh")" = 0:700
test "$(stat -c '%u:%a' "$R/phase")" = 0:600
test ! -L "$R/window.sh" && test ! -L "$R/phase"
test ! -e "$R/phase.next" && test ! -L "$R/phase.next"
test ! -e "$R/rollback.log" && test ! -L "$R/rollback.log"
test ! -e "$R/reconciled-acceptance.json" && test ! -L "$R/reconciled-acceptance.json"
test "$(cat "$R/phase")" = POST_PENDING
printf '%s  %s\n' \
  35ff22b86fee36d89b9ffab29fa7209686fb15693358e2a081717720de77950c "$R/window.sh" \
  e5191cfe0b11cd1bcff9d423c59c8c539fa86b15de9c6aa95b3a30562996dd46 "$R/install.log" \
  67331fffadbd0536ebbfdee29dd3a52c5b3630676cce99423c3437958042e32f "$R/pre-stop.json" \
  116e29d34dfa1a03c84f783c7950162d21f1b4cc713891f4073f42520a1b60e0 "$R/live-candidate-pins.txt" | sha256sum -c --strict -
quiet() {
  test -z "$(systemctl list-jobs --no-legend --no-pager)" || return 1
  local found
  found=$(ps -eo pid,comm,args | awk '$2 ~ /^(bash|python(3([.][0-9]+)?)?)$/ && $0 ~ /window[.]sh|bundle[.]py/ {print}') || return 1
  test -z "$found"
}
quiet
c=$(mktemp "$R/closure-c.XXXXXXXX")
/bin/bash "$R/window.sh" "$R" post > "$c" 2>&1 || { cat "$c"; exit 1; }
grep -Fx PI_POST_PASS "$c"
grep -Fx 'owner/disarm_control/ipc.py c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf' "$c"
printf 'WINDOWS_EVIDENCE_REQUIRED\n'
read -r -t 180 -p 'CLOSE plus manifest, archive, TLS, 60S SHA256: ' decision manifest archive tls observation extra </dev/tty
test "$decision" = CLOSE && test -z "$extra"
for digest in "$manifest" "$archive" "$tls" "$observation" "$1"; do
  [[ "$digest" =~ ^[a-f0-9]{64}$ ]]
done
test "$archive" = 29abd59cc298631e319d3a86c511393a6da9c6bb245e472ba5de8bfc61e51f52
test "$observation" = ffe6c90049f36b2fc1fd96788b4aac491e34367db29b6d4f52a21ae89af293e6
shopt -s nullglob
manifests=("$R"/mutable.*/SHA256SUMS)
test "${#manifests[@]}" = 1
printf '%s  %s\n' "$manifest" "${manifests[0]}" | sha256sum -c --strict -
quiet
test "$(cat "$R/phase")" = POST_PENDING
final=$(mktemp "$R/closure-final-c.XXXXXXXX")
/bin/bash "$R/window.sh" "$R" post > "$final" 2>&1 || { cat "$final"; exit 1; }
grep -Fx PI_POST_PASS "$final"
quiet
python3 -B - "$R" "$c" "$final" "$manifest" "$archive" "$tls" "$observation" "$1" <<'PY'
import datetime, hashlib, json, os, sys, tempfile
from pathlib import Path
r, first, final, manifest, archive, tls, observation, script = sys.argv[1:]
root=Path(r)
traces={}
for tag,name in (("initial",first),("final",final)):
    p=Path(name)
    samples=[json.loads(line) for line in p.read_text().splitlines() if line.startswith('{"utc":')]
    assert len(samples)==1 and samples[0]["owner_pid"]==240446,samples
    assert samples[0]["serial_sole_owner"] is True and samples[0]["inhibit"] is True
    traces[tag]={"file":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest(),"owner_pid":240446}
record={"timestamp_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "previous_phase":"POST_PENDING","final_phase":"ACCEPTED",
        "original_a_exit":1,"closure_method":"operator-approved post-install reconciliation",
        "backup_manifest_sha256":manifest,"mutable_archive_sha256":archive,
        "windows_tls_evidence_sha256":tls,"observation_60s_sha256":observation,
        "closure_script_sha256":script,"block_c":traces}
with tempfile.NamedTemporaryFile(mode="w",dir=root,prefix="closure-record.",delete=False) as f:
    json.dump(record,f,indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
os.link(f.name,root/"reconciled-acceptance.json")
PY
sync -f "$R"
# Exact existing atomic phase writer from the pinned window.sh.
phase() { printf "%s\n" "$1" > "$R/phase.next"; mv -T "$R/phase.next" "$R/phase"; sync -f "$R"; }
phase ACCEPTED
test "$(cat "$R/phase")" = ACCEPTED
printf 'TRANSACTION_RECONCILED=ACCEPTED\n'
sha256sum "$R/reconciled-acceptance.json" "$R/phase"
cat "$R/reconciled-acceptance.json"
