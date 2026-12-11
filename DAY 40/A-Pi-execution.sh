(
set -euo pipefail
sudo -v
R=$(sudo mktemp -d /var/tmp/ugv-stage-b-root.XXXXXXXX)
printf 'ROOT=%s\n' "$R"
sudo install -m 0700 /dev/null "$R/window.sh"
sudo tee "$R/window.sh" >/dev/null <<'STAGE_B_WINDOW'
set -Eeuo pipefail
umask 077
ZIP=/var/tmp/ugv-stage-b-final-source-9f84da1.zip
OLD=/var/tmp/ugv-stage-b.mvy3wcv5/staged
BOOT=405333c7-30c0-45ee-aedb-6fcb3f08fd68
US=(ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service)
R=$1
mode=$2
[[ "$R" =~ ^/var/tmp/ugv-stage-b-root\.[a-zA-Z0-9]+$ ]]
test "$(stat -c "%u:%a" "$R")" = 0:700
test ! -L "$R"
case "$mode" in
  install|recover)
    install -d -m 0700 /run/ugv-stage-b-window
    test ! -L /run/ugv-stage-b-window
    test "$(stat -c "%u:%a" /run/ugv-stage-b-window)" = 0:700
    exec 9>/run/ugv-stage-b-window/lock
    flock -n 9
    ;;
  post) ;;
  *) exit 2 ;;
esac
test "$(cat /proc/sys/kernel/random/boot_id)" = "$BOOT"
if test "$mode" = install; then
cp -- "$ZIP" "$R/source.zip"
test "$(stat -c %s "$R/source.zip")" -eq 147639
printf "%s  %s\n" cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf "$R/source.zip" | sha256sum -c --strict -
python3 -B - "$R" << "PY"
import stat,sys,zipfile
from pathlib import Path
r=Path(sys.argv[1])
with zipfile.ZipFile(r/"source.zip") as z:
    names=set()
    for i in z.infolist():
        n=i.filename
        parts=n.rstrip("/").split("/")
        assert parts[0]=="ugv-stage-b-final-source-9f84da1" and all(x not in ("",".","..") for x in parts)
        assert chr(92) not in n and n not in names
        assert stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG,stat.S_IFDIR)
        names.add(n)
    z.extractall(r)
PY
fi
PIN="$R/ugv-stage-b-final-source-9f84da1"
BUNDLE="$R/staged"
INSTALLER="$PIN/DAY 31/integration/bundle.py"
if test "$mode" = install; then
  test ! -L "$OLD"
cp -a --no-preserve=ownership -- "$OLD" "$BUNDLE"
chmod -R go-w -- "$PIN" "$BUNDLE"
fi
printf "%s  %s\n" cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf "$R/source.zip" | sha256sum -c --strict -
test -z "$(find "$PIN" "$BUNDLE" \( ! -type f ! -type d \) -print -quit)"
test -z "$(find "$PIN" "$BUNDLE" \( ! -user root -o -perm /022 \) -print -quit)"
verify_tree() {
  local dir=$1 count=$2
  (cd "$dir"
    test "$(wc -l < SHA256SUMS)" -eq "$count"
    cmp <({ cut -c 67- SHA256SUMS | sed 's/\r$//'; printf "SHA256SUMS\n"; } | LC_ALL=C sort) \
        <(find . -type f -printf "%P\n" | LC_ALL=C sort)
    sha256sum -c --strict SHA256SUMS)
}
verify_tree "$PIN" 63
verify_tree "$BUNDLE" 35
cmp "$PIN/DAY 33/FILE-MANIFEST.json" "$BUNDLE/manifest.json"
cmp "$PIN/DAY 33/STAGE-B-SHA256SUMS" "$BUNDLE/SHA256SUMS"
CLEAR=/var/tmp/ugv-day40-readback-root.i5325MYA/clear-backend-sock
test -f "$CLEAR" && test ! -L "$CLEAR"
test "$(stat -c "%u:%a" "$(dirname "$CLEAR")")" = 0:700
test "$(stat -c "%u:%a" "$CLEAR")" = 0:600
printf "%s  %s\n" eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03 "$CLEAR" | sha256sum -c --strict -
check_inhibit() {
  python3 -B - "$PIN/DAY 31/hold-only-recovery" << "PY"
import sys
sys.path.insert(0,sys.argv[1])
from start_hold_only import check_inhibit,INHIBIT
check_inhibit(INHIBIT)
PY
}
guard() {
  for u in "${US[@]}"; do
    test "$(systemctl show "$u" -p ActiveState --value)" = inactive || return 1
    test "$(systemctl show "$u" -p MainPID --value)" = 0 || return 1
  done
  /usr/local/libexec/ugv-pixhawk-owners | python3 -Bc "import json,sys; x=json.load(sys.stdin); assert x.get(\"complete\") is True and x.get(\"owners\")==[]" || return 1
  check_inhibit
}
pins() {
  python3 -B - "$INSTALLER" "$BUNDLE" "$1" << "PY"
import importlib.util,json,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location("sealed",sys.argv[1])
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
p=Path(sys.argv[2])
m=json.loads((p/"manifest.json").read_text())
kind=sys.argv[3]
wanted=m["original"] if kind=="known" else m[kind]
for k,v in (wanted|b.DEPENDENCIES).items():
    actual=b.digest(b.live(k))
    print(k,actual)
    allowed={v}
    if kind=="known" and k in m["original"]:allowed.add(m["candidate"][k])
    if actual not in allowed:raise SystemExit(f"Unknown or unexpected pin: {k}")
b.require_recovery(p)
PY
}
start_units() {
  systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
}
stage_a_socket() {
  local s=/run/ugv-pixhawk-control/backend.sock
  if test -e "$s" || test -L "$s"; then
    test ! -L "$s" && test -S "$s" && test "$(stat -c "%U:%G" "$s")" = ugvs2:ugv-rpc-owner || return 1
    /bin/bash "$CLEAR"
  fi
}
READBACK=/var/tmp/ugv-day40-readback-root.i5325MYA
ANCHOR='s=c571c017305746ccb3847e265dc3972c;i=9eb7;b=405333c730c045eeaedb6fcb3f08fd68;m=22737b1dc;t=6625a1e4ccee6;x=5f5cdbebad3f7c49'
snapshot() {
  test "$(stat -c "%u:%a" "$READBACK")" = 0:700
  printf "%s  %s\n" \
    38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be "$READBACK/record_hold_stability.py" \
    ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12 "$READBACK/hold_observer.py" | sha256sum -c --strict - >&2
  timeout 25s python3 -B - "$READBACK" "$ANCHOR" "$BOOT" "$1" "$R/pre-stop.json" << "PY"
import json, re, stat, subprocess, sys
from pathlib import Path
from pwd import getpwnam
from grp import getgrnam
base, anchor, boot, phase, baseline = sys.argv[1:]
sys.path.insert(0,base)
from hold_observer import load_recorder, get_stop, release_contract
r,_=load_recorder(Path(base)/"record_hold_stability.py")
before=json.loads(Path(baseline).read_text()) if phase!="pre" else None
row=r.sample_pi(before["journal_cursor"] if before else anchor, preflight=True)
row["release_contract"]=release_contract(get_stop(r))
r.release_blocked=lambda x: x["release_contract"] is True and x["release_permit"] is None
assert not row["errors"] and not r.events_for(row,None,set(),0),row
assert row["pi_boot_id"]==boot and row["serial_sole_owner"] is True and row["owner_active"] is True,row
assert row["undervoltage_flags"]==0,row
assert row["apply_only"] in (None,1) and row["service"] in (None,0),row
assert all(v>=9993158 for v in row["fc_uptime_sources"].values()),row
if before:
    assert r.fc_reboot(row,before) is False,row
if phase=="pre":
    assert row["owner_pid"]==19508,row
if phase=="post":
    assert row["owner_pid"]!=before["owner_pid"],row
units={}
for u in ("ugv-hmi","ugv-command-gateway","ugv-hmi-auth"):
    output=r.stdout("systemctl","show",u+".service","-p","ActiveState","-p","SubState","-p","MainPID","-p","NRestarts")
    x=dict(line.split("=",1) for line in output.splitlines())
    assert x["ActiveState"]=="active" and x["SubState"]=="running" and x["NRestarts"]=="0" and int(x["MainPID"])>0,x
    units[u]=x
assert int(units["ugv-hmi"]["MainPID"])==row["owner_pid"],units
sock="/run/ugv-pixhawk-control/backend.sock"
st=Path(sock).lstat()
assert stat.S_ISSOCK(st.st_mode) and st.st_uid==getpwnam("ugvs2").pw_uid and st.st_gid==getgrnam("ugv-rpc-owner").gr_gid
assert any(sock in line and f"pid={row['owner_pid']}," in line for line in r.stdout("ss","-xlpnH").splitlines())
for args,unit,address in (
    (("ss","-xlpnH"),"ugv-command-gateway","/run/ugv-command/ingress.sock"),
    (("ss","-tlpnH"),"ugv-hmi-auth","127.0.0.1:8083"),
):
    assert any(address in line and f"pid={units[unit]['MainPID']}," in line for line in r.stdout(*args).splitlines()),unit
row["units"]=units
print(json.dumps(row))
PY
}
runtime_imports() {
  local pkg=/opt/ugv-disarm/package owner=/var/lib/ugv-day30-4e59f5a/payload/owner
  timeout 20s runuser -u ugvs2 -- env "PYTHONPATH=$owner:$pkg" /opt/ugv-disarm/venv-owner/bin/python -B -c "import disarm_control.engine, pymavlink, serial"
  timeout 20s runuser -u ugv-command -- env "PYTHONPATH=$pkg" /opt/ugv-disarm/venv-owner/bin/python -B -c "import disarm_control.gateway"
  timeout 20s runuser -u ugv-hmi -- env "PYTHONPATH=$pkg/auth:$pkg" /opt/ugv-disarm/venv-auth/bin/python -B -c "import flask, gunicorn, web_hmi.app"
}
storage() {
  python3 -B - "$R" "$1" << "PY"
import collections, os, shutil, sys
from pathlib import Path
r,n=sys.argv[1],int(sys.argv[2])
needs=collections.Counter()
locations={}
for p in (r,"/home/ugvs2","/opt/ugv-disarm/package","/var/lib/ugv-day30-4e59f5a/payload"):
    dev=os.stat(p).st_dev
    locations[dev]=p
    if p in (r,"/home/ugvs2"):
        needs[dev]+=n
for dev,p in locations.items():
    free=shutil.disk_usage(p).free
    assert free>=needs[dev]+64*1024**2 and os.statvfs(p).f_favail>=256,(p,free,needs[dev])
    print(p,free,needs[dev],file=sys.stderr)
PY
}
phase() { printf "%s\n" "$1" > "$R/phase.next"; mv -T "$R/phase.next" "$R/phase"; sync -f "$R"; }
if test "$mode" = post; then
  test "$(cat "$R/phase")" = POST_PENDING
  pins candidate
  runtime_imports
  snapshot post
  warnings=$(journalctl -q -b --since "$(cat "$R/start-at")" -u ugv-hmi -u ugv-hmi-auth -u ugv-command-gateway --no-pager -p warning)
  if test -n "$warnings"; then printf "%s\n" "$warnings"; exit 1; fi
  log=$(journalctl -q -b --since "$(cat "$R/start-at")" -u ugv-hmi -u ugv-hmi-auth -u ugv-command-gateway --no-pager)
  test -n "$log"
  printf "%s\n" "$log"
  if printf "%s\n" "$log" | grep -Ei "traceback|exception|failed|fault|timed out|permission denied"; then exit 1; fi
  printf "PI_POST_PASS\n"
  exit
fi
if test "$mode" = recover; then
  current=$(cat "$R/phase")
  case "$current" in
    STOP_PENDING|BACKUP_PENDING|INSTALL_PENDING|POST_PENDING|RECOVERY_PENDING) ;;
    *) printf "No recovery authorised for phase %s\n" "$current"; exit 1 ;;
  esac
  systemctl show "${US[@]}" -p ActiveState -p MainPID -p NRestarts
  pins known
  check_inhibit
  read -r -t 120 -p "Confirm physical protections and rollback admission (RECOVER): " ack </dev/tty
  test "$ack" = RECOVER
  if pins original && snapshot recovered; then
    phase RECOVERED
    exit
  fi
  phase RECOVERY_PENDING
  systemctl stop "${US[@]}"
  guard
  pins known
  if ! pins original; then
    python3 -B "$INSTALLER" rollback "$BUNDLE" >> "$R/rollback.log" 2>&1
  fi
  pins original
  stage_a_socket
  start_units
  runtime_imports
  snapshot recovered
  phase RECOVERED
  exit
fi
trap "printf \"Interrupted. Reconnect and use block D for %s\n\" \"$R\" >&2; exit 1" HUP INT TERM
paths=(var/lib/ugv-pixhawk var/lib/ugv-hmi home/ugvs2/.local/state/ugv-hmi)
estimate=$(du --apparent-size -csB1 -- "${paths[@]/#//}" | tail -1 | cut -f1)
entries=$(find "${paths[@]/#//}" -print | wc -l)
storage "$((2*estimate + 8192*entries + 32*1024**2))"
pins original > "$R/live-original-pins.txt"
runtime_imports
printf "PRE TLS: run the Windows Root CA v2 block now.\n"
read -r -t 120 -p "Type HTTPS_ROOT_V2_PASS from the Windows terminal: " pre_tls </dev/tty
test "$pre_tls" = HTTPS_ROOT_V2_PASS
snapshot pre > "$R/pre-stop.json"
phase STOP_PENDING
systemctl stop "${US[@]}"
guard
phase BACKUP_PENDING
systemctl show "${US[@]}" -p ActiveState -p MainPID -p NRestarts > "$R/stopped-units.txt"

D=$(mktemp -d "$R/mutable.XXXXXXXX")
python3 -B - << "PY"
import glob,os
roots=("/var/lib/ugv-pixhawk","/var/lib/ugv-hmi","/home/ugvs2/.local/state/ugv-hmi")
for fd in glob.glob("/proc/[0-9]*/fd/[0-9]*"):
    try:
        path=os.readlink(fd)
        if not any(path==r or path.startswith(r+"/") for r in roots):continue
        info=fd.replace("/fd/","/fdinfo/")
        flags=int(next(x.split()[1] for x in open(info) if x.startswith("flags:")),8)
        if flags&os.O_ACCMODE:raise SystemExit(f"Writer still open: {fd}")
    except (FileNotFoundError,ProcessLookupError):continue
PY
find "${paths[@]/#//}" -xdev -printf "%y %m %U:%G %s %T@ %p\n" | LC_ALL=C sort > "$D/files-before.txt"
find "${paths[@]/#//}" -xdev -type f -print0 | sort -z | xargs -0 -r sha256sum > "$D/content-pins.txt"
archive_bytes=$(tar --one-file-system --numeric-owner --acls --xattrs -C / -cpf - -- "${paths[@]}" | wc -c)
storage "$((archive_bytes + 32*1024**2))"
tar --one-file-system --numeric-owner --acls --xattrs -C / -cpf "$D/mutable.tar" -- "${paths[@]}"
test "$(stat -c %s "$D/mutable.tar")" -eq "$archive_bytes"
find "${paths[@]/#//}" -xdev -printf "%y %m %U:%G %s %T@ %p\n" | LC_ALL=C sort > "$D/files-after.txt"
cmp "$D/files-before.txt" "$D/files-after.txt"
sha256sum -c --strict "$D/content-pins.txt"
tar --compare --numeric-owner --acls --xattrs -f "$D/mutable.tar" -C /
systemctl cat "${US[@]}" > "$D/effective-units.txt"
cp -- "$R/stopped-units.txt" "$D/"
journalctl -b -u ugv-hmi.service -u ugv-hmi-auth.service -u ugv-command-gateway.service --no-pager > "$D/units-journal.txt"
(cd "$D"; sha256sum mutable.tar *.txt > SHA256SUMS)
export_bytes=$(du --apparent-size -csB1 -- "$D" | tail -1 | cut -f1)
python3 -B - "$export_bytes" << "PY"
import os, shutil, sys
p="/home/ugvs2"
assert shutil.disk_usage(p).free>=int(sys.argv[1])+64*1024**2 and os.statvfs(p).f_favail>=256
PY
storage 0
E=$(mktemp -d /home/ugvs2/ugv-stage-b-export.XXXXXXXX)
install -o ugvs2 -g ugvs2 -m 0600 "$D/mutable.tar" "$D/SHA256SUMS" "$D/"*.txt "$E/"
chown ugvs2:ugvs2 "$E"
bhash=$(sha256sum "$D/mutable.tar" | cut -d" " -f1)
printf "BACKUP_EXPORT=%s\nMUTABLE_SHA=%s\nEXPORT_BYTES=%s\n" "$E" "$bhash" "$export_bytes"
read -r -t 600 -p "Windows PASS: paste exact mutable.tar SHA256: " ack </dev/tty
test "$ack" = "$bhash"
guard
pins original > "$R/final-original-pins.txt"
phase INSTALL_PENDING
if python3 -B "$INSTALLER" install "$BUNDLE" > "$R/install.log" 2>&1; then
  printf "INSTALL_EXIT=0\n"
else
  rc=$?; printf "INSTALL_EXIT=%s\n" "$rc"; cat "$R/install.log"; exit "$rc"
fi
pins candidate > "$R/live-candidate-pins.txt"
guard
date --iso-8601=seconds > "$R/start-at"
start_units
phase POST_PENDING
systemctl show "${US[@]}" -p ActiveState -p SubState -p MainPID -p NRestarts
/usr/local/libexec/ugv-pixhawk-owners
wait_backend_listener() {
  local sock=/run/ugv-pixhawk-control/backend.sock
  local deadline=$((SECONDS+15)) pid listeners
  while (( SECONDS < deadline )); do
    pid=$(timeout 1s systemctl show ugv-hmi.service -p MainPID --value) || return 1
    if [[ "$pid" =~ ^[1-9][0-9]*$ ]] && test -S "$sock" && test ! -L "$sock" &&
       test "$(timeout 1s stat -c "%U:%G" "$sock")" = ugvs2:ugv-rpc-owner; then
      listeners=$(timeout 1s ss -xlpnH) || return 1
      if awk -v path="$sock" -v peer="pid=$pid," '
          $2=="LISTEN" && $5==path && index($0,peer) {ok=1}
          END {exit !ok}
        ' <<< "$listeners"; then
        return 0
      fi
    fi
    sleep 0.25
  done
  printf "Owner backend listener readiness timed out\n" >&2
  return 1
}
wait_backend_listener
journalctl -u ugv-hmi.service -u ugv-command-gateway.service -u ugv-hmi-auth.service -n 45 --no-pager
printf "POST CHECK: complete the accepted read-only acceptance in a separate terminal. Evidence root=%s\n" "$R"
read -r -t 600 -p "Type POST_PASS only after all checks pass: " answer </dev/tty
test "$answer" = POST_PASS
snapshot post > "$R/final-safety.json"
phase ACCEPTED
printf "INSTALL_WINDOW_PASS\n"
STAGE_B_WINDOW
sudo /bin/bash -n "$R/window.sh"
sudo /bin/bash "$R/window.sh" "$R" install
)
