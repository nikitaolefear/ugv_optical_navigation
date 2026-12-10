# DAY40 — HANDOVER

**Перший крок — короткий read-only startup check.** Stage B staged і static backup PASS. Live Stage B install та physical brake acceptance ще не виконано. Live motion BLOCKED.

## Збережені Stage B шляхи

```text
W=/var/tmp/ugv-stage-b.mvy3wcv5
PIN=/var/tmp/ugv-stage-b.mvy3wcv5/ugv-stage-b-final-source-9f84da1
BUNDLE=/var/tmp/ugv-stage-b.mvy3wcv5/staged
INSTALLER=/var/tmp/ugv-stage-b.mvy3wcv5/ugv-stage-b-final-source-9f84da1/DAY 31/integration/bundle.py
ZIP=/var/tmp/ugv-stage-b-final-source-9f84da1.zip
```

ZIP source pin `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`, 147639 bytes, SHA-256 `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`. Windows копія перебуває в `C:\Users\user\UGV-Day30\integration-d67\DAY 35\stage-b-final-package\`. Windows backup tar — `C:\Users\user\Documents\UGV-Day39-secure-20261210\stage-b-preinstall\stage-b-preinstall.tar`, SHA-256 `4d800c41316335f82dac2071d9f63d2311b80350d8384266656309b2f10c8a24`. У цій самій теці `BACKUP-MANIFEST.json` і `SHA256SUMS`.

## Порядок початку

1. За операторським допуском зробити короткий startup check. Звірити boot ID, Owner PID/NRestarts, sole serial ownership, journal/USB, fresh FC heartbeat, режим і DISARMED, STOP, trusted inhibit, movement false, PWM999/999, RELEASE blocking, ExternalNav OFF/0, диск та inode. DAY39 останнє підтвердження — PID 199312, NRestarts 0, HOLD/DISARMED. Після reboot не припускати ані той самий PID, ані збереження HOLD. Зміну режиму розглядати лише з окремим допуском.
2. Перевірити збережені ZIP, 63 source checks, staged `manifest.json` і `SHA256SUMS` проти DAY33, 35 staged checks та Windows backup manifest. Якщо `/var/tmp` очищено, після дозволу відновити погоджений ZIP і перевірений **staged subtree** з Windows backup у новий приватний staging. Спочатку перевірити Windows tar SHA, витягувати тільки записаний staged subtree у приватний каталог і перевірити pinned manifest, 35/35 hashes та inventory після перенесення. Production originals і unit files лишаються резервною копією. Зафіксувати фактичні нові W/PIN/BUNDLE/INSTALLER/ZIP.
3. Виконати fresh installation preflight. Перевірити всі 7 originals, відсутність 3 additions, 5 dependencies, 2 recovery pins, production runtime paths, effective units і версії package. Перевірити Windows backup і запаси диска. При невідомому digest або якщо стан захистів не підтверджено, зупинити підготовку до install.
4. Отримати **окремий письмовий install-допуск** з підтвердженою фізичною ізоляцією, фіксацією платформи, обома гальмами APPLY та доступним STOP. За потреби зробити консистентний backup SQLite/WAL чи іншого mutable state підтримуваним методом або після погодженої зупинки writers. Static backup 52 файлів цього не покриває.
5. Запустити лише погоджений sealed Stage B installer за точними командами зі staging report. Перед зміною переконатися, що три UGV units inactive, serial вільний, trusted inhibit збережений. Після install звірити 10 candidate hashes, dependencies і recovery, штатно відновити служби та пройти read-only post-install acceptance. За визначених runbook помилок використати штатний rollback у межах допуску. [Точні install/rollback команди](STAGE-B-LIVE-STAGING-AND-BACKUP.md)
6. Окремо погодити та пройти фізичне brake acceptance. Оптичне калібрування та підготовку реального каналу тяги виконувати після відповідних допусків. До них LIVE MOTION — BLOCKED.

35MIN USB/HOLD або exclusive readback не повторювати без нової технічної причини. Offline first linear motion `47d09d792ad37b8b408876cb588a0d55b9eb4009` і D6.12 candidate `a18bb6037dfaa5da47cf3d584898c4f507de5b70` залишаються окремими неперевіреними кандидатами. [DAY39 final refs і докази](DAY39-FINAL-REPORT.md)
