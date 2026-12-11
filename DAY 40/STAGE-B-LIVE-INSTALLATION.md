# ЗВІТ CODEX LOCAL | DAY 40 — LIVE STAGE B INSTALLATION

**LIVE STAGE B INSTALLATION — BLOCKED, NOT RUN.** Fresh preflight PASS, але штатний `sudo -n` повернув `a password is required`. Root staging, service stop і mutable backup не запускалися. Усі три UGV services працювали на момент перевірки. Встановлення потребує виконання нижче у власному SSH-терміналі оператора.

- Current boot HOLD gate — PASS, `88e3cb0ba6b2415f8e5648d9055f8dc18dd837da`, Windows JSONL SHA-256 `34db313cf040ba656fb9722cdecbbfcf073c5dfeab7b803fe15995b12a251071`. Попередні тести не повторювалися.
- Fresh preflight 2026-12-11 11:49:48Z — PASS. Boot `405333c7-30c0-45ee-aedb-6fcb3f08fd68`, Owner PID 19508, NRestarts 0, sole serial ownership, три units active/running, HOLD/DISARMED. HEARTBEAT 0,992 с, FC uptime 9993158 мс, fresh PWM999/999, STOP/inhibit active, movement false, RELEASE blocked, reset unavailable, ExternalNav OFF/0. Journal coverage від HOLD post snapshot, USB events 0, undervoltage 0. Диск 3687231488 bytes, inode 1658367 на перевірених шляхах. HTTPS `/login` 200 через Root CA v2 із перевіркою IP.
- Static backup і всі 7 записів Windows checksum manifest — PASS. SHA-256 tar `4d800c41316335f82dac2071d9f63d2311b80350d8384266656309b2f10c8a24`. Windows evidence — `C:\Users\user\Documents\UGV-Day40-secure-20261211\stage-b-installation\`. Порожнє місце призначення mutable backup — `C:\Users\user\Documents\UGV-Day40-secure-20261211\stage-b-mutable\`.
- DAY39 source verification 63/63, staged 35/35 і manifest equivalence збережено. Root staging verification, stop/backup, final live pins, install, candidate verification, post-install і rollback — NOT RUN у DAY40 installation window.

## Операторський execution block

Запускати лише у підтвердженому install window зі свіжим preflight, без паралельних операторських дій. Сервісне вікно і фізичні захисти мають охоплювати можливий rollback. Скопіювати блок як одну операцію в Pi SSH-термінал. Sudo password вводити лише там. Перед початком підготувати окремий Windows PowerShell для отримання backup. Після позначки `BACKUP_EXPORT` запустити Windows блок нижче, а після `POST CHECK` виконати окремі read-only перевірки з [DAY39 runbook](../DAY%2039/STAGE-B-LIVE-STAGING-AND-BACKUP.md). Лише якщо вони пройшли, ввести `POST_PASS`.

```bash
sudo -v
sudo /bin/bash -c '
set -Eeuo pipefail
umask 077
ZIP=/var/tmp/ugv-stage-b-final-source-9f84da1.zip
OLD=/var/tmp/ugv-stage-b.mvy3wcv5/staged
BOOT=405333c7-30c0-45ee-aedb-6fcb3f08fd68
US=(ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service)
test "$(cat /proc/sys/kernel/random/boot_id)" = "$BOOT"
test "$(systemctl show ugv-hmi.service -p MainPID --value)" = 19508
test "$(systemctl show ugv-hmi.service -p NRestarts --value)" = 0
for u in "${US[@]}"; do test "$(systemctl show "$u" -p ActiveState --value)" = active; done
R=$(mktemp -d /var/tmp/ugv-stage-b-root.XXXXXXXX)
printf "ROOT=%s\n" "$R"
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
PIN="$R/ugv-stage-b-final-source-9f84da1"
BUNDLE="$R/staged"
INSTALLER="$PIN/DAY 31/integration/bundle.py"
test ! -L "$OLD"
cp -a --no-preserve=ownership -- "$OLD" "$BUNDLE"
chmod -R go-w -- "$PIN" "$BUNDLE"
test -z "$(find "$PIN" "$BUNDLE" \( ! -type f ! -type d \) -print -quit)"
test -z "$(find "$PIN" "$BUNDLE" \( ! -user root -o -perm /022 \) -print -quit)"
verify_tree() {
  local dir=$1 count=$2
  (cd "$dir"
    test "$(wc -l < SHA256SUMS)" -eq "$count"
    cmp <({ cut -c 67- SHA256SUMS; printf "SHA256SUMS\n"; } | LC_ALL=C sort) \
        <(find . -type f -printf "%P\n" | LC_ALL=C sort)
    sha256sum -c --strict SHA256SUMS)
}
verify_tree "$PIN" 63
verify_tree "$BUNDLE" 35
cmp "$PIN/DAY 33/FILE-MANIFEST.json" "$BUNDLE/manifest.json"
cmp "$PIN/DAY 33/STAGE-B-SHA256SUMS" "$BUNDLE/SHA256SUMS"
python3 -B - "$R" << "PY"
import os,shutil,sys
for p in (sys.argv[1],"/opt/ugv-disarm/package","/var/lib/ugv-day30-4e59f5a/payload"):
    assert shutil.disk_usage(p).free>=64*1024**2 and os.statvfs(p).f_favail>=256,p
PY
CLEAR=/var/tmp/ugv-day40-readback-root.i5325MYA/clear-backend-sock
test -f "$CLEAR" && test ! -L "$CLEAR"
test "$(stat -c "%u:%a" "$(dirname "$CLEAR")")" = 0:700
test "$(stat -c "%u:%a" "$CLEAR")" = 0:600
printf "%s  %s\n" eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03 "$CLEAR" | sha256sum -c --strict -
guard() {
  for u in "${US[@]}"; do
    test "$(systemctl show "$u" -p ActiveState --value)" = inactive || return 1
    test "$(systemctl show "$u" -p MainPID --value)" = 0 || return 1
  done
  /usr/local/libexec/ugv-pixhawk-owners | python3 -Bc "import json,sys; x=json.load(sys.stdin); assert x.get(\"complete\") is True and x.get(\"owners\")==[]" || return 1
  python3 -B - "$PIN/DAY 31/hold-only-recovery" << "PY"
import sys
sys.path.insert(0,sys.argv[1])
from start_hold_only import check_inhibit,INHIBIT
check_inhibit(INHIBIT)
PY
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
for k,v in (m[sys.argv[3]]|b.DEPENDENCIES).items():
    actual=b.digest(b.live(k))
    print(k,actual)
    if actual!=v:raise SystemExit(f"Pin mismatch: {k}")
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
stopped=0
attempted=0
accepted=0
recover() {
  local rc=$?
  trap - EXIT
  trap "" HUP INT TERM
  if test "$stopped" -eq 1 && test "$accepted" -eq 0; then
    systemctl stop "${US[@]}" || exit 1
    guard || exit 1
    if test "$attempted" -eq 1; then
      python3 -B "$INSTALLER" rollback "$BUNDLE" > "$R/rollback.log" 2>&1 || { cat "$R/rollback.log"; exit 1; }
    fi
    pins original > "$R/recovered-pins.txt" || exit 1
    stage_a_socket || exit 1
    start_units || exit 1
    systemctl show "${US[@]}" -p ActiveState -p MainPID -p NRestarts
    printf "STAGE_A_RESTORE_STARTED — run read-only safety checks\n"
  fi
  exit "$rc"
}
trap recover EXIT
trap "exit 1" HUP INT TERM
pins original > "$R/live-original-pins.txt"
stopped=1
systemctl stop "${US[@]}"
guard
systemctl show "${US[@]}" -p ActiveState -p MainPID -p NRestarts > "$R/stopped-units.txt"

D=$(mktemp -d /var/tmp/ugv-stage-b-mutable-root.XXXXXXXX)
paths=(var/lib/ugv-pixhawk var/lib/ugv-hmi home/ugvs2/.local/state/ugv-hmi)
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
tar --numeric-owner --acls --xattrs -C / -cpf "$D/mutable.tar" -- "${paths[@]}"
find "${paths[@]/#//}" -xdev -printf "%y %m %U:%G %s %T@ %p\n" | LC_ALL=C sort > "$D/files-after.txt"
cmp "$D/files-before.txt" "$D/files-after.txt"
sha256sum -c --strict "$D/content-pins.txt"
tar --compare --numeric-owner --acls --xattrs -f "$D/mutable.tar" -C /
systemctl cat "${US[@]}" > "$D/effective-units.txt"
cp -- "$R/stopped-units.txt" "$D/"
journalctl -b -u ugv-hmi.service -u ugv-hmi-auth.service -u ugv-command-gateway.service --no-pager > "$D/units-journal.txt"
(cd "$D"; sha256sum mutable.tar *.txt > SHA256SUMS)
E=$(mktemp -d /home/ugvs2/ugv-stage-b-export.XXXXXXXX)
install -o ugvs2 -g ugvs2 -m 0600 "$D/mutable.tar" "$D/SHA256SUMS" "$D/"*.txt "$E/"
chown ugvs2:ugvs2 "$E"
bhash=$(sha256sum "$D/mutable.tar" | cut -d" " -f1)
printf "BACKUP_EXPORT=%s\nMUTABLE_SHA=%s\n" "$E" "$bhash"
read -r -t 600 -p "Windows PASS: paste exact mutable.tar SHA256: " ack
test "$ack" = "$bhash"
guard
pins original > "$R/final-original-pins.txt"
attempted=1
if python3 -B "$INSTALLER" install "$BUNDLE" > "$R/install.log" 2>&1; then
  printf "INSTALL_EXIT=0\n"
else
  rc=$?; printf "INSTALL_EXIT=%s\n" "$rc"; cat "$R/install.log"; exit "$rc"
fi
pins candidate > "$R/live-candidate-pins.txt"
guard
start_units
systemctl show "${US[@]}" -p ActiveState -p SubState -p MainPID -p NRestarts
/usr/local/libexec/ugv-pixhawk-owners
ss -xlH | grep -F /run/ugv-pixhawk-control/backend.sock
journalctl -u ugv-hmi.service -u ugv-command-gateway.service -u ugv-hmi-auth.service -n 45 --no-pager
printf "POST CHECK: complete the accepted read-only acceptance in a separate terminal. Evidence root=%s\n" "$R"
read -r -t 600 -p "Type POST_PASS only after all checks pass: " answer
test "$answer" = POST_PASS
accepted=1
printf "INSTALL_WINDOW_PASS\n"
'
```

Windows backup block. Ввести шлях `BACKUP_EXPORT` і звірити SHA-256, який друкує Pi. Запускати у власному Windows PowerShell.

```powershell
$e = Read-Host 'BACKUP_EXPORT'
if ($e -notmatch '^/home/ugvs2/ugv-stage-b-export\.[A-Za-z0-9]+$') { throw 'Unexpected export directory' }
$key = Join-Path $env:USERPROFILE '.ssh\id_ed25519'
$private = Join-Path $env:USERPROFILE 'Documents\UGV-Day40-secure-20261211\stage-b-mutable'
$d = Join-Path $private (Split-Path -Leaf $e)
if (Test-Path -LiteralPath $d) { throw 'Backup directory already exists' }
$names = 'mutable.tar','SHA256SUMS','files-before.txt','files-after.txt','content-pins.txt','effective-units.txt','stopped-units.txt','units-journal.txt'
New-Item -ItemType Directory -Path $d -ErrorAction Stop | Out-Null
$remoteFiles = $names | ForEach-Object { "ugvs2@192.168.110.60:$e/$_" }
scp -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i $key @remoteFiles $d
if ($LASTEXITCODE -ne 0) { throw 'Backup transfer failed' }
$lines = Get-Content -LiteralPath "$d/SHA256SUMS"
if ($lines.Count -ne 7) { throw 'Incomplete backup manifest' }
foreach ($line in $lines) {
  $hash,$name = $line -split '  ',2
  if ($name -notin $names -or (Get-FileHash -LiteralPath "$d/$name").Hash.ToLowerInvariant() -ne $hash) {
    throw "Backup verification failed: $name"
  }
}
tar.exe -tf "$d/mutable.tar" | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Backup archive unreadable' }
(Get-FileHash -LiteralPath "$d/mutable.tar").Hash.ToLowerInvariant()
```

Після restore звірити усі три units, Owner NRestarts 0 і sole ownership, socket identity, production imports і gateway/auth connectivity, HTTPS 200 через Root CA v2, HOLD/DISARMED, свіжий HEARTBEAT і FC uptime, PWM, STOP, inhibit, movement false, RELEASE blocked, reset false, OFF/0, журнал та відсутність startup exceptions. Ввести `POST_PASS` лише після всіх перевірок. Backup checkpoint або post-check timeout повертає Stage A через trap. За невідомих live SHA sealed rollback відмовляється, і оператор має зберегти inhibit та докази. Якщо SSH втрачено, не запускати повторно, спочатку перевірити фактичний стан та журнали. Mutable archive не розпаковувати у live roots.

**READY FOR NEXT STAGE B ACCEPTANCE STEP — NO.** Потрібен власний SSH-термінал оператора з інтерактивним sudo та фактичне проходження backup/install/post-check. **PHYSICAL BRAKE ACCEPTANCE — NOT RUN. STAGE C/D INSTALLATION — NOT RUN. LIVE MOTION — BLOCKED.**
