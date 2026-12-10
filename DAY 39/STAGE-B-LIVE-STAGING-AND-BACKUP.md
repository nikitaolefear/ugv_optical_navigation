# ЗВІТ CODEX LOCAL | DAY 39 — LIVE STAGE B STAGING AND BACKUP

**STAGING — PASS. BACKUP — PASS для статичного pre-install комплекту. LIVE BASELINE COMPATIBILITY — PASS. READY FOR OPERATOR INSTALLATION ADMISSION — YES. LIVE INSTALLATION — NOT RUN.**

Допуск охоплював transfer, sealed stage і backup. За повідомленням оператора FULL POWER1 ACCEPTANCE — PASS в експлуатаційних межах, АКБ → DC-DC → Pixhawk POWER1, Pi → Pixhawk прямим USB. Використано раніше прийняті 35MIN HOLD, readback та USB evidence. Повторних stability tests не було.

| Перевірка | Результат |
| --- | --- |
| Windows / Pi source | 147639 bytes, обидва SHA-256 `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`, Windows blob `3a8d7c65c4be74ea747e1ecb9a1661dd316c774e` у source pin `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` |
| Sealed validation | 63/63 source; 35/35 staged; staged manifest і SHA256SUMS побайтово збіглися з DAY33. Єдиний Git виклик на Pi — локальний `git apply` усередині sealed stage |
| Stage A | 7/7 originals, 3/3 additions absent, 5/5 dependencies, 2/2 recovery pins. Усі 17 перевірок збіглися до і після |
| Runtime | Owner і gateway — `/opt/ugv-disarm/venv-owner/bin/python`. Auth HMI — `/opt/ugv-disarm/venv-auth/bin/python`. Імпорти підтвердили engine та inhibit в обох production roots, gateway і IPC, Flask та web_hmi.app, Gunicorn, pymavlink і pyserial. Перевірено imports під SSH identity, із фактичними venv, cwd і Python paths |
| Owner / safety | PID 199312 → 199312, NRestarts 0 → 0, sole serial owner, HOLD/DISARMED, HEARTBEAT 0,975 → 0,783 с, STOP true, trusted inhibit active, movement false, fresh PWM999/999, RELEASE BRAKE_SERVICE_REQUIRED, ExternalNav OFF/0 |
| Kernel / disk | Незмінний Pi boot ID `7569f63c-9a3e-49bf-8aef-56a7fb27021e`, журнал перекриває від попереднього HOLD post-test cursor до поточного post-staging. Нових USB-подій 0. Доступні байти 5331656704 → 5330288640, inode 1673970 → 1673817 на всіх трьох перевірених шляхах |
| Production state | Перед/після збіглися effective systemd unit SHA, unit states і всі production pins. Owner stop/restart, install і rollback не виконувались |

## Фактичні шляхи Pi

```text
W=/var/tmp/ugv-stage-b.mvy3wcv5
PIN=/var/tmp/ugv-stage-b.mvy3wcv5/ugv-stage-b-final-source-9f84da1
BUNDLE=/var/tmp/ugv-stage-b.mvy3wcv5/staged
INSTALLER=/var/tmp/ugv-stage-b.mvy3wcv5/ugv-stage-b-final-source-9f84da1/DAY 31/integration/bundle.py
ZIP=/var/tmp/ugv-stage-b-final-source-9f84da1.zip
```

## Windows backup

`C:\Users\user\Documents\UGV-Day39-secure-20261210\stage-b-preinstall\`. Потоковий `stage-b-preinstall.tar` створено тільки на Windows, **686080 bytes**, SHA-256 `4d800c41316335f82dac2071d9f63d2311b80350d8384266656309b2f10c8a24`. Прочитано й перевірено 52 regular files, включно з 7 live originals із повними шляхами та tar metadata, 2 recovery files, 8 effective unit/drop-in source files і повним staged bundle. У `BACKUP-MANIFEST.json` є absence evidence, dependency digests, hashes і mode/UID/GID/mtime, посилання на перевірений Windows ZIP. Поруч збережено pre/post snapshots, runtime paths, staging log і `SHA256SUMS`; усі записи Windows SHA-256 manifest звірено повторним читанням.

Штатний rollback матеріал перевірено за checksum, виконання rollback не перевірялося в live. Mutable state (SQLite/WAL, журнали, сесії та runtime/FC cache) не входить у цей консистентний статичний backup. Якщо майбутнє вікно потребує відновлення mutable state, зробити окремий фінальний backup через підтримуваний application backup або після погодженої зупинки відповідних writers. Логи та runtime secrets залишаються приватними.

## Майбутнє install window — команди підготовлено, не виконано

1. На Windows звірити приватний `SHA256SUMS` і backup tar перед допуском. Після допуску зробити fresh read-only preflight, включно з HOLD/DISARMED, trusted inhibit, фізичною ізоляцією та журналом. Якщо змінився boot або protection state, повторно підтвердити допуск і baseline. Підтвердити, що відповідні Owner/gateway/HMI environments та pinned recovery досі на місці.
2. Для виконання як root використовувати нову приватну копію з фактичного staging path. Перевірити Windows backup перед будь-яким stop. Приклад Windows:

```powershell
$d = Join-Path $env:USERPROFILE 'Documents\UGV-Day39-secure-20261210\stage-b-preinstall'
Get-Content -LiteralPath (Join-Path $d 'SHA256SUMS') | ForEach-Object {
    $expected,$name = $_ -split '  ',2
    if ((Get-FileHash -LiteralPath (Join-Path $d $name)).Hash.ToLowerInvariant() -ne $expected) {
        throw "Backup checksum mismatch: $name"
    }
}
```

3. В окремо погодженому операторському Pi SSH-вікні, під root Bash:

```bash
set -euo pipefail
W=/var/tmp/ugv-stage-b.mvy3wcv5
PIN="$W/ugv-stage-b-final-source-9f84da1"
BUNDLE="$W/staged"
ZIP=/var/tmp/ugv-stage-b-final-source-9f84da1.zip
US=(ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service)
printf '%s  %s\n' cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf "$ZIP" | sha256sum -c --strict -
R=$(mktemp -d /var/tmp/ugv-stage-b-root.XXXXXXXX)
unzip -q "$ZIP" -d "$R"
cp -a -- "$BUNDLE" "$R/staged"
PIN="$R/ugv-stage-b-final-source-9f84da1"
BUNDLE="$R/staged"
INSTALLER="$PIN/DAY 31/integration/bundle.py"
(cd "$PIN" && sha256sum -c --strict SHA256SUMS)
cmp "$PIN/DAY 33/STAGE-B-SHA256SUMS" "$BUNDLE/SHA256SUMS"
cmp "$PIN/DAY 33/FILE-MANIFEST.json" "$BUNDLE/manifest.json"
(cd "$BUNDLE" && sha256sum -c --strict SHA256SUMS)
df -h "$R" /opt/ugv-disarm/package /var/lib/ugv-day30-4e59f5a/payload
df -i "$R" /opt/ugv-disarm/package /var/lib/ugv-day30-4e59f5a/payload

verify_live() {
  python3 -B - "$INSTALLER" "$BUNDLE" "$1" <<'PY'
import importlib.util, json, sys
from pathlib import Path
spec=importlib.util.spec_from_file_location("sealed_bundle", sys.argv[1])
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
root=Path(sys.argv[2])
manifest=json.loads((root/"manifest.json").read_text())
for name, expected in (manifest[sys.argv[3]] | b.DEPENDENCIES).items():
    if b.digest(b.live(name)) != expected:
        raise SystemExit(f"Live pin mismatch: {name}")
b.require_recovery(root)
print("Live target, dependency and recovery pins PASS")
PY
}
guard_window() {
  for unit in "${US[@]}"; do
    test "$(systemctl show "$unit" -p ActiveState --value)" = inactive || return 1
    test "$(systemctl show "$unit" -p MainPID --value)" = 0 || return 1
  done
  /usr/local/libexec/ugv-pixhawk-owners | python3 -c     'import json,sys; x=json.load(sys.stdin); sys.exit(0 if x.get("complete") is True and x.get("owners")==[] else 1)' || return 1
  python3 -B - "$PIN/DAY 31/hold-only-recovery" <<'PY'
import sys
sys.path.insert(0,sys.argv[1])
from start_hold_only import check_inhibit, INHIBIT
check_inhibit(INHIBIT)
PY
}
verify_live original
# Before this line, confirm fresh preflight, Windows backup, ≥64 MiB/inodes on each FS,
# explicit install admission and physical safety. Preserve the inhibit marker.
systemctl stop "${US[@]}"
guard_window
verify_live original
python3 -B "$INSTALLER" install "$BUNDLE"
verify_live candidate
systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
systemctl show "${US[@]}" -p Id -p ActiveState -p SubState -p MainPID -p NRestarts
/usr/local/libexec/ugv-pixhawk-owners
ss -xlH | grep -F /run/ugv-pixhawk-control/backend.sock
journalctl -u ugv-hmi.service -n 40 --no-pager
```

Post-install acceptance — усі units active/running, новий Owner як sole serial owner, backend listener, HTTPS `/login` 200, HOLD/DISARMED, свіжий HEARTBEAT, PWM999/999, STOP, movement false, trusted inhibit, RELEASE blocked, ExternalNav OFF/0, відсутність нових USB/FC faults. Для HOLD checker використати відомий на цьому boot свіжий readback згідно з прийнятою процедурою. Inhibit лишається на місці. PASS цього кроку не дає допуску до руху.

За install/post-check помилки і в межах дозволу на rollback зберегти журнал, використати ті самі `R`, `INSTALLER`, `BUNDLE` та функції вище:

```bash
systemctl stop "${US[@]}"
guard_window
(cd "$BUNDLE" && sha256sum -c --strict SHA256SUMS)
python3 -B "$INSTALLER" rollback "$BUNDLE"
verify_live original
# Stage A може лишити stale backend socket. За потреби використати окремо
# перевірений погоджений DAY39 helper лише після guard_window і підтвердження
# очікуваного власника. Helper має відмовити при наявності listener.
systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
systemctl show "${US[@]}" -p Id -p ActiveState -p SubState -p MainPID -p NRestarts
/usr/local/libexec/ugv-pixhawk-owners
ss -xlH | grep -F /run/ugv-pixhawk-control/backend.sock
```

Якщо rollback відхиляє невідомий digest, helper не може підтвердити stale socket або service start не проходить, припинити процедуру й зберегти докази. Повторити ті самі read-only захисти після відновлення. [Прийнятий install/rollback runbook](../DAY%2035/STAGE-B-FINAL-INSTALLATION-RUNBOOK.md)

**PRODUCTION FILES MODIFIED — NO. PIXHAWK MODIFIED — NO. LIVE MOTION — BLOCKED.** На Pi записано погоджений ZIP та приватний staged bundle. Інших production змін, file deletion, Git fetch/pull/clone/gc, команд керування й повторного readback не було.

КІНЕЦЬ ЗВІТУ CODEX LOCAL
