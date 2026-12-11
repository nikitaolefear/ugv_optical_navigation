# ЗВІТ CODEX LOCAL | DAY 40 — LIVE STAGE B INSTALLATION

**LIVE STAGE B INSTALLATION — BLOCKED, NOT RUN.** Fresh preflight PASS, але штатний `sudo -n` повернув `a password is required`. Root staging, service stop і mutable backup не запускалися. Усі три UGV services працювали на момент перевірки. Встановлення потребує виконання нижче у власному SSH-терміналі оператора.

- Current boot HOLD gate — PASS, `88e3cb0ba6b2415f8e5648d9055f8dc18dd837da`, Windows JSONL SHA-256 `34db313cf040ba656fb9722cdecbbfcf073c5dfeab7b803fe15995b12a251071`. Попередні тести не повторювалися.
- Fresh preflight 2026-12-11 11:49:48Z — PASS. Boot `405333c7-30c0-45ee-aedb-6fcb3f08fd68`, Owner PID 19508, NRestarts 0, sole serial ownership, три units active/running, HOLD/DISARMED. HEARTBEAT 0,992 с, FC uptime 9993158 мс, fresh PWM999/999, STOP/inhibit active, movement false, RELEASE blocked, reset unavailable, ExternalNav OFF/0. Journal coverage від HOLD post snapshot, USB events 0, undervoltage 0. Диск 3687231488 bytes, inode 1658367 на перевірених шляхах. HTTPS `/login` 200 через Root CA v2 із перевіркою IP.
- Static backup і всі 7 записів Windows checksum manifest — PASS. SHA-256 tar `4d800c41316335f82dac2071d9f63d2311b80350d8384266656309b2f10c8a24`. Windows evidence — `C:\Users\user\Documents\UGV-Day40-secure-20261211\stage-b-installation\`. Порожнє місце призначення mutable backup — `C:\Users\user\Documents\UGV-Day40-secure-20261211\stage-b-mutable\`.
- DAY39 source verification 63/63, staged 35/35 і manifest equivalence збережено. Root staging verification, stop/backup, final live pins, install, candidate verification, post-install і rollback — NOT RUN у DAY40 installation window.

## A. Pi execution

Use an interactive SSH terminal during the admitted install and rollback window. Confirm traction isolation, vehicle restraint, both brakes applied and a reachable STOP. Verify the DAY39 Windows static backup and retain the printed ROOT. At PRE TLS run the Windows TLS block from C. The Pi then takes a fresh read-only sample immediately before stopping the services. Use B at BACKUP_EXPORT and C at POST CHECK.

```bash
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
```

Keep 64 MiB and 256 inodes free on staging and production filesystems. A reserves space before stopping services. After confirming the writers are stopped, A measures the exact tar stream before allocating it. The reserve includes both copies on a shared filesystem, and the export check uses the actual archive and evidence size.

## B. Windows backup verification

Run in a separate Windows PowerShell window. Enter the printed SHA in A only after all verification succeeds.

```powershell
$e = Read-Host 'BACKUP_EXPORT'
if ($e -notmatch '^/home/ugvs2/ugv-stage-b-export\.[A-Za-z0-9]+$') { throw 'Unexpected export directory' }
$key = Join-Path $env:USERPROFILE '.ssh\id_ed25519'
$private = Join-Path $env:USERPROFILE 'Documents\UGV-Day40-secure-20261211\stage-b-mutable'
$d = Join-Path $private (Split-Path -Leaf $e)
if (Test-Path -LiteralPath $d) { throw 'Backup directory already exists' }
$names = 'mutable.tar','SHA256SUMS','files-before.txt','files-after.txt','content-pins.txt','effective-units.txt','stopped-units.txt','units-journal.txt'
$bytes = [long](Read-Host 'EXPORT_BYTES from Pi')
$expectedTar = Read-Host 'MUTABLE_SHA from Pi'
if ($bytes -le 0 -or $expectedTar -cnotmatch '^[a-f0-9]{64}$') { throw 'Invalid Pi export evidence' }
if ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($private)).AvailableFreeSpace -lt ($bytes + 64MB)) {
  throw 'Insufficient Windows space'
}
New-Item -ItemType Directory -Path $d -ErrorAction Stop | Out-Null
$remoteFiles = $names | ForEach-Object { "ugvs2@192.168.110.60:$e/$_" }
scp -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i $key @remoteFiles $d
if ($LASTEXITCODE -ne 0) { throw 'Backup transfer failed' }
$lines = Get-Content -LiteralPath "$d/SHA256SUMS"
if ($lines.Count -ne 7) { throw 'Incomplete backup manifest' }
$expected = $names | Where-Object { $_ -cne 'SHA256SUMS' }
$seen = @()
foreach ($line in $lines) {
  if ($line -cnotmatch '^([a-f0-9]{64})  ([a-z0-9.-]+)$') { throw 'Malformed manifest entry' }
  $hash,$name = $Matches[1],$Matches[2]
  if ($name -cnotin $expected -or $name -cin $seen -or
      (Get-FileHash -LiteralPath (Join-Path $d $name) -ErrorAction Stop).Hash.ToLowerInvariant() -cne $hash) {
    throw "Backup verification failed: $name"
  }
  $seen += $name
}
if (@($expected | Where-Object { $_ -cnotin $seen }).Count) { throw "Missing manifest entry" }
tar.exe -tf "$d/mutable.tar" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Backup archive unreadable' }
$actual = (Get-FileHash -LiteralPath "$d/mutable.tar").Hash.ToLowerInvariant()
if ($actual -cne $expectedTar) { throw "Pi archive SHA mismatch" }
$actual
```

## C. Read-only post-install acceptance

After POST CHECK enter the same ROOT in a second Pi SSH terminal. Checks cover candidate and dependency hashes, recovery pins, production imports, runtime listeners and identities, FC uptime continuity, journal, HOLD/DISARMED, fresh heartbeat and PWM, STOP, inhibit, motion denial, RELEASE and STOP RESET denial, ExternalNav OFF/0 and startup logs. The accepted DAY40 brake readback applies on this boot only while FC uptime continuity holds. Contradictory fresh parameter values fail the check.

```bash
(
set -euo pipefail
read -r -p 'ROOT: ' R
[[ "$R" =~ ^/var/tmp/ugv-stage-b-root\.[a-zA-Z0-9]+$ ]]
sudo /bin/bash "$R/window.sh" "$R" post
)
```

Run this Windows TLS block both at PRE TLS and after the installation. It verifies the endpoint IP and trusts only the pinned Root CA v2.

```powershell
$thumb = '79513247F550BF3DFB7387308A9987C832CDF7C5'
$ca = Get-ChildItem Cert:\CurrentUser\Root,Cert:\LocalMachine\Root |
  Where-Object Thumbprint -EQ $thumb | Select-Object -First 1
if (!$ca) { throw 'Pinned Root CA v2 unavailable' }
$der = [Convert]::ToBase64String($ca.RawData)
@"
import base64, ssl, urllib.request
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
ctx.load_verify_locations(cadata=base64.b64decode("$der"))
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
                                    urllib.request.HTTPSHandler(context=ctx))
with opener.open("https://192.168.110.60/login", timeout=8) as response:
    if response.status != 200:
        raise SystemExit(f"HTTPS status {response.status}")
print("HTTPS_ROOT_V2_PASS")
"@ | python -
if ($LASTEXITCODE -ne 0) { throw 'HTTPS /login failed' }
```

Save the two outputs privately. Enter POST_PASS in A only after PI_POST_PASS, HTTPS_ROOT_V2_PASS and complete journal review. A takes another safety sample before recording ACCEPTED.

## D. Emergency recovery

After an SSH disconnect, HUP, timeout or process failure, retain physical protections and ROOT. HUP/INT/TERM end the interactive shell with a message. An SSH disconnect can leave the job running. A checkpoint timeout ends the window with an error. SIGKILL executes no handler. Reconnect and inspect the job and systemd state before using D. If the original process or a service job is still running, wait and inspect again. D takes the same lock as A. Do not start A again.

```bash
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
```

D requires the same boot, intact root staging, trusted inhibit and a known SHA for every target. If Stage A is already healthy, D verifies it without restarting. If all targets match either sealed state, D uses the existing installer rollback only when a Stage B target remains. If any live hash or phase is unknown, root staging is unavailable, or a gate fails, preserve evidence and escalate. A missing phase means this orchestration had not entered the stop window. An ACCEPTED phase closes this emergency window.

D restores only sealed static files and services. It never extracts mutable.tar or restores SQLite/WAL/SHM, auth state, permits, leases, STOP RESET approvals or control permissions from backup. Validate the recovered state with the fresh snapshot and Windows TLS check. Live rollback and persisted mutable-state behavior were not exercised.

**LIVE STAGE B INSTALLATION ? NOT RUN. PHYSICAL BRAKE ACCEPTANCE ? NOT RUN. LIVE MOTION ? BLOCKED.**

## Local verification

Bash, PowerShell and embedded Python syntax checks passed. The Windows manifest fixture accepted the exact seven entries and rejected duplicate, foreign, traversal, missing and incorrect-hash cases. A WSL2 process fixture verified retained phase and lock behavior after HUP, SIGKILL and timeout. The fixture used no live services or installer. SSH loss and Stage B execution on the Pi were not exercised in this correction.

**READY FOR OPERATOR EXECUTION — YES**, subject to the fresh gates and operator confirmations in A through D.

## Operator execution checkpoint

- Fresh read-only preflight at 2026-12-11 13:58:23 UTC passed on boot 405333c7-30c0-45ee-aedb-6fcb3f08fd68. Owner PID 19508, all three units active/running with zero restarts, sole serial ownership, HOLD/DISARMED, heartbeat age 0.813 s, FC uptime 17708158 ms, fresh PWM 999/999, STOP and trusted inhibit active, movement false, RELEASE blocked, STOP RESET unavailable, ExternalNav OFF/0. Kernel journal covered the window with zero USB events and zero undervoltage flags. HTTPS /login returned 200 through pinned Root CA v2.
- Windows worktree and remote matched the accepted execution commit 221517bb131a6662e7dd8a55c424f7c7fa0b37c4 before this evidence update. Windows sealed ZIP source inventory and checksums passed 63/63. The live staged tree passed 35/35 and both manifest comparisons. Live ZIP size and SHA matched the Windows copy. Installer SHA matched on both sides: bb5482d97cadbcbaf022ccab0be5ac8ff0f54c53c882345e80528cadd8d41a3a. The expected IPC hash is a candidate pin only until verified after the live installation.
- Block A copied verbatim from the accepted commit to the private Windows evidence directory as A-Pi-execution.sh. Its SHA-256 is e7fa31fd3352af941537b3403136fe43c16077adca264b1d166d6e8f934bfb66. Blocks A–D are unchanged by this update.
- Fresh seven-condition admission and the interactive operator checkpoints are pending. No root staging, service stop, mutable backup, installer execution, candidate verification, post-install acceptance or rollback was observed. Private evidence remains on Windows.

**LIVE STAGE B INSTALLATION — BLOCKED at operator admission. PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**

## Privileged execution attempt

The operator reconfirmed all seven admission conditions. The agent's pinned SSH session passed sudo -n true and returned effective UID 0 in the PTY. Fresh read-only preflight at 2026-12-11 14:06:12 UTC passed on the same boot with Owner PID 19508, FC uptime 18177158 ms, HOLD/DISARMED, heartbeat age 0.911 s, fresh PWM 999/999, STOP and trusted inhibit active, movement false, RELEASE and STOP RESET blocked, ExternalNav OFF/0, zero USB events and no undervoltage flags.

The unmodified block A ran in the PTY and exited 1 at verify_tree on the source inventory, before PRE TLS or any service stop. The retained private root directory is /var/tmp/ugv-stage-b-root.I9Ml0uFI. The ZIP size and hash matched. The file-list comparison reported byte 29, line 1. All 63 sealed source SHA256SUMS entries have CRLF terminators, and the cut-based inventory retains the trailing CR. A read-only diagnostic normalized the comparison stream and confirmed exact inventory equality. Strict file checksum verification passed 63/63 source entries and 35/35 staged entries. The package, manifests, installer and approved blocks A-D were left unchanged.

No phase file exists. Owner 19508, gateway 971 and auth 1362 remained active with NRestarts=0. Sole serial ownership remained with 19508. The mutable backup, Windows verification, installer, live candidate pins, post-install acceptance and rollback were not reached. No retry was attempted.

**LIVE STAGE B INSTALLATION — BLOCKED by the source inventory line-ending comparison.**

## CRLF inventory correction

Block A strips only the terminal CR from the names read from the sealed SHA256SUMS before comparing inventory. The file count, exact comparison, strict SHA256 check, sealed inputs and all other gates are unchanged. Blocks B–D match the previous commit byte for byte.

```diff
-    cmp <({ cut -c 67- SHA256SUMS; printf "SHA256SUMS\n"; } | LC_ALL=C sort) \
+    cmp <({ cut -c 67- SHA256SUMS | sed 's/\r$//'; printf "SHA256SUMS\n"; } | LC_ALL=C sort) \
```

WSL2 tests passed for CRLF and LF. The function rejected a missing file, an unexpected file, a duplicate manifest entry at the original line count, and an incorrect SHA256. A private temporary extraction of the original sealed ZIP passed 63/63. The ZIP and embedded installer matched their previous SHA256 pins. No sealed manifest, staged bundle or production file was changed.

Use the updated A-Pi-execution.sh from the private Windows evidence directory. The tracked copy lives beside this report. Run the launch block after a fresh operator admission. Paste the verified block A into SSH, then use the existing B–D procedures.

```powershell
$a = Join-Path $env:USERPROFILE 'Documents\UGV-Day40-secure-20261211\stage-b-installation\A-Pi-execution.sh'
if ((Get-FileHash -LiteralPath $a).Hash -cne 'C25537E42E109E65BEDBD10C093D6EAE613C1820AD95328A8ECD7F4C62D7BDBD') {
    throw 'Block A SHA256 mismatch'
}
Set-Clipboard -Value ([IO.File]::ReadAllText($a))
ssh -t -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i "$env:USERPROFILE\.ssh\id_ed25519" ugvs2@192.168.110.60
```

Read-only Pi status confirmed Owner PID 19508 and all three services active/running with NRestarts=0.

**READY FOR OPERATOR INSTALLATION RETRY — YES. LIVE INSTALLATION — NOT RUN. LIVE MOTION — BLOCKED.**

## Live Stage B retry on accepted CRLF correction

- The operator reconfirmed all seven conditions. SSH sudo -n true passed, and block A matched the approved SHA. Fresh preflight at 14:23:04 UTC passed with Owner 19508, the same Pi boot, HOLD/DISARMED, fresh PWM 999/999 and continuing FC uptime. The pre-stop Root CA v2 HTTPS check passed.
- Root stage /var/tmp/ugv-stage-b-root.9dHdTRM6 passed exact source inventory and SHA256 63/63, staged inventory and SHA256 35/35, manifest equivalence and original live pins. Three services stopped and the serial owner list was empty under the backup guard. The quiesced mutable archive and its metadata passed consistency comparison and Windows block B verified all seven manifest entries. Mutable tar SHA256 29abd59cc298631e319d3a86c511393a6da9c6bb245e472ba5de8bfc61e51f52. The archive and diagnostics remain private on Windows.
- The sealed installer exited 0. All 10 live candidate hashes matched and installed Owner IPC SHA256 was c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf. All three services started, with Owner 240446, gateway 240445, auth 240444 and zero restarts.
- A exited 1 after recording POST_PENDING and before its POST CHECK prompt. Its immediate post-start owner probe returned an empty list, and the next command, the backend socket listener check, did not proceed to the prompt. On follow-up Owner 240446 held the sole serial descriptor and the backend listener. Unmodified block C returned PI_POST_PASS at 14:24:47 UTC, with HOLD/DISARMED, heartbeat age 0.251 s, continuous FC uptime, fresh PWM 999/999, STOP and trusted inhibit active, movement false, RELEASE blocked, STOP RESET unavailable, ExternalNav OFF/0 and no USB events. Windows post-install HTTPS returned 200 through pinned Root CA v2. The A acknowledgement was never issued and phase remained POST_PENDING.
- Block D started in a separate terminal. It showed POST_PENDING, all three services active and no systemd jobs. It exited 1 before its CONTINUE prompt at the process-search pipeline under set -e when no original orchestration or installer process matched. No rollback was executed. No second install was attempted. The installed Stage B files remain in place without completed orchestration acceptance.

**LIVE STAGE B INSTALLATION — FAIL (installer succeeded, orchestration acceptance incomplete and rollback blocked). PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**

## Post-install acceptance recovery

Stage B remains installed. The original orchestration has exited, its flock was available, no installer or recovery process was present, and systemd had no queued jobs. The root window was preserved. Its phase is POST_PENDING, with no phase.next and no rollback log. Original root window SHA256: 35ff22b86fee36d89b9ffab29fa7209686fb15693358e2a081717720de77950c.

- The original staged block C returned PI_POST_PASS and exit 0. Live candidate targets 10/10, production dependencies 5/5 and recovery files 2/2 matched. Owner IPC SHA256: c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf.
- Production imports and the startup journal gate passed. The backend socket was ugvs2:ugv-rpc-owner mode 0660, listening under sole serial Owner PID 240446. Gateway 240445 and auth 240444 had their expected listeners. All three services were active/running with NRestarts=0.
- Read-only observation ran for 61.363 seconds, 28/28 valid samples. Maximum sample gap 2.358 s and maximum HEARTBEAT age 0.970 s. Continuous uptime, HOLD/DISARMED, fresh PWM999/999, STOP, trusted inhibit, movement false, RELEASE blocked, STOP RESET unavailable, zero USB events and ExternalNav TX off/sent0 held. Eight Windows HTTPS probes returned 200 through pinned Root CA v2. The observation JSONL SHA256 is ffe6c90049f36b2fc1fd96788b4aac491e34367db29b6d4f52a21ae89af293e6. Private root, C, HTTPS and observation evidence remain on Windows.
- The accepted DAY35 post-install section and DAY39 handover do not require a separate 35-minute endurance test for this acceptance. Physical brake acceptance remains a separate admission.

### Transaction closure proposal for separate approval

The accepted A writes ACCEPTED only after its live terminal receives POST_PASS and a final snapshot passes. The accepted C is read-only. D recovers Stage A. No approved operation resumes POST_PENDING after the A process exits. This acceptance records runtime evidence without changing the original A exit result or closing the transaction.

For a separately reviewed minimal reconciliation, add one explicit root-only reconcile-post entry point, scoped to the existing root window /var/tmp/ugv-stage-b-root.9dHdTRM6. Acquire its existing orchestration flock, require no pending service jobs, confirm root ownership and pinned staging, require the same boot and POST_PENDING, then rerun the unmodified C and validate a fresh pinned-TLS result and the recorded seven-entry Windows backup evidence. Under separate operator approval, write a dedicated reconciled-acceptance evidence record with those digests and use the existing atomic phase routine to close the current window. Record the original A exit 1 and the recovery disposition independently. Reject any mismatch without touching phase. This entry point would only close the existing window, with no service lifecycle or installer operations. No phase write or entry-point execution was performed here.

### Offline fixes

A now polls for up to 15 seconds, with per-probe timeouts, for a real backend socket with the expected owner/group and a listening PID matching the service MainPID. D now permits an empty process match, rejects a matching live process, and fails if process inspection itself fails. Offline fixtures passed for delayed success, wrong PID, wrong owner, failed socket query, systemctl timeout, no previous process, active installer, active orchestration, and failed process inspection. Bash syntax passed. Blocks B and C are unchanged.

Updated offline A SHA256: 43fdb385b3c464bc9a770d324a408d068b258d3d17f333b7125398bd4289719c. Updated offline D SHA256: 3a559b8b0a97e0e8705f7d67d36a39d55da0a7a833be1a4b0683b1bc0662ade3. The archived Windows launch command above refers to the previous execution attempt. The new A/D were not copied to or executed on the Pi.

**STAGE B INSTALLED — YES. POST-INSTALL ACCEPTANCE — PASS. TRANSACTION CLOSED — NO. READY FOR PHYSICAL BRAKE ACCEPTANCE — NO pending transaction reconciliation and separate operator admission. LIVE MOTION — BLOCKED.**

## Transaction closure

The operator separately approved closure and confirmed vehicle restraint, physical traction isolation, both brakes independently applied and an accessible independent STOP. SSH sudo -n true passed. The single-purpose RECONCILE-STAGE-B.sh was syntax checked and delivered with SHA256 506fdb88f19372b465851959bed775e0a55eee299abdec87b4f775ad019d81b7. The first SSH transport did not deliver the TTY response. It was interrupted before any phase write. The same verified script then ran in a PTY with inherited terminal input.

The script held the existing /run/ugv-stage-b-window/lock using flock on descriptor 9. It verified the same Pi boot, root-owned staging and original orchestration, no competing installer/recovery process or pending systemd job, and the exact POST_PENDING phase. The pinned original block C passed twice under the lock, covering live targets 10/10, dependencies 5/5, recovery files 2/2, IPC SHA256 c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf, imports, service listeners and safe state. Windows revalidated the exact seven-entry backup manifest and archive. The manifest SHA matched the retained root copy. Fresh HTTPS through pinned Root CA v2 passed, and the existing 61.363 s observation digest matched.

At 2026-12-11 14:34:18.856325 UTC the script wrote a separate reconciliation evidence record and used the original same-directory phase.next, mv -T and sync -f sequence to atomically replace POST_PENDING with ACCEPTED. The record preserves original_a_exit=1. No POST_PASS was submitted to the original A. Independent readback confirmed ACCEPTED. Reconciliation JSON SHA256: f4e031467dff8a230deefed17b92c737f9a4399fbfd3138b06aa1658bcf57b98. Windows copies of the phase, JSON and final block C log matched their hashes. At 14:34:27 UTC Owner was still PID 240446 and the sole serial owner. All three units were active/running with NRestarts=0. HOLD/DISARMED, heartbeat age 0.807 s, continuing FC uptime, fresh PWM 999/999, STOP/inhibit active, movement false, RELEASE blocked, STOP RESET unavailable, ExternalNav OFF/0 and zero USB events were confirmed. HTTPS returned 200 after closure. The installed files, services and Pixhawk parameters were not modified during closure.

### Next operator gate

Open a separate admission titled **physical brake acceptance** under DAY35 sections 8 and 10, DAY36 section 6 and the DAY31 operator checklist. Confirm stable HOLD, VESC C/D isolated, mechanical restraint, both mechanisms visible, independent STOP in reach and VESC ±2% unchanged. Establish the documented, separately authorized brake-service prerequisites before any RELEASE. The current HOLD-only profile still reports BRAKE_SERVICE_REQUIRED. Preserve the inhibit and hold the gate if the approved prerequisites cannot be established.

In that later admission, verify fresh tablet telemetry and the clamped indication, then observe the left and right mechanisms independently for the existing APPLY/RELEASE/APPLY sequence. Record each clamp time and any asymmetry. Follow the checklist for the repeat pair, Wi-Fi loss and browser/session behavior. Abort on motion, isolation loss, asymmetric response or unavailable STOP. PWM is command evidence; both mechanisms need direct observation. The DAY35 section 8 stop/start socket-reclaim smoke is optional and separately admitted. No mandatory post-install restart or repeat 35-minute observation was identified for this gate.

**STAGE B INSTALLED — YES. POST-INSTALL ACCEPTANCE — PASS. TRANSACTION CLOSED — YES. READY FOR PHYSICAL BRAKE ACCEPTANCE ADMISSION — YES. PHYSICAL BRAKE ACCEPTANCE — NOT RUN. LIVE MOTION — BLOCKED.**
