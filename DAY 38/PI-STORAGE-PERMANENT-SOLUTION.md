# ЗВІТ LOCAL CODEX | DAY 38 — PERMANENT STORAGE SOLUTION

Дата — 09.12.2026.

**Робоча модель:** Git, збірка, дані діагностики й історія залишаються на Windows/WSL. Pi обслуговує наявні runtime roots і приймає лише підготовлений installer package у приватний inbox. Shell SSH лишається доступним. Поточний backup шести тимчасових packs є окремою операцією оператора.

## 1. Production залежності від checkout

| Служба | Локальні докази | Висновок щодо `.git` |
| --- | --- | --- |
| `ugv-hmi.service` (Owner) | Попередній read-only зріз зафіксував WorkingDirectory `/var/lib/ugv-day30-4e59f5a/payload/owner`. Збережений drop-in запускає venv та `/usr/local/libexec/ugv/start_hold_only.py`. | Залежності від checkout або Git metadata у перевіреній конфігурації немає. |
| `ugv-hmi-auth.service` | Попередній зріз зафіксував WorkingDirectory `/opt/ugv-disarm/package/auth`. Baseline містить Flask app і runtime inputs під frontend root. | Залежності від checkout або Git metadata у перевірених шляхах немає. |
| `ugv-command-gateway.service` | Прийнятий baseline пінує gateway у `/opt/ugv-disarm/package/disarm_control/gateway.py`. Runbook визначає unit серед трьох installer gates. | Для gateway module залежності від `.git` не знайдено. Ефективний live unit і його drop-ins ще потрібно звірити. |
| nginx / `ugv-hmi-nginx-bind.service` | Локальний unit запускає `/usr/local/libexec/ugv/render_ugv_hmi_bind.py`. | У цьому unit Git path відсутній. |

Джерела — [Owner drop-in](../DAY%2031/hold-only-recovery/zzzz-day30-4e59f5a.conf), [baseline acquisition](../DAY%2036/PI-BASELINE-ACQUISITION.md), [Stage B runbook](../DAY%2035/STAGE-B-FINAL-INSTALLATION-RUNBOOK.md), [nginx bind unit](../DAY%2031/patches/hmi-nginx-bind/ugv-hmi-nginx-bind.service).

Перед майбутнім перенесенням оператор звіряє `systemctl cat` і `systemctl show` для чотирьох UGV units та nginx. Перевірити `WorkingDirectory`, `ExecStartPre`, `ExecStart`, `ExecStartPost`, drop-ins, `EnvironmentFile`/PYTHONPATH, timers і cron для сервісних користувачів. Простежити symlink і runtime imports до кінцевих шляхів, перевірити відкриті дескриптори на checkout/.git. Вивід із credentials залишається приватним. Якщо checkout містить потрібні runtime-файли, їх залишають на місці й окремо додають у відповідний чинний package за його процедурою. До вилучення `.git` усі фактичні залежності повинні бути розв’язані.

## 2. Windows backup і перевірка відновлення

1. Дочекатися завершення копіювання шести packs і перевірки їх власного manifest. Попередній DAY 37 backup, копії `pi-baseline` та тимчасові packs є додатковими джерелами. Повний відновлюваний checkout з усіма локальними refs та унікальними файлами вони самі по собі не підтверджують. [DAY 37 backup record](../DAY%2037/BACKUP-MIGRATION-CLEANUP-REPORT.md)
2. У погоджене вікно закрити Remote-SSH workspace, відключити автоматизації Git і припинити записи до checkout. Підтвердити абсолютний шлях репозиторію. Підготувати **новий** приватний Windows-каталог для архіву та окреме місце у Linux filesystem WSL для тестового restore. Перевірити місце на обох томах. При 12,65 GiB на джерелі потрібне місце щонайменше для архіву й повного відновлення одночасно, плюс запас.
3. Використати наведені нижче команди лише після допуску. Вони читають Pi по SSH і пишуть великий архів безпосередньо на Windows. На Pi tar-файл не створюється. Запускати з WSL Bash, де перенаправлення stdout передає байти без перетворення. SSH host key має бути вже відомий цьому клієнту.
4. Перевірити SHA-256 архіву перед restore, порівняти source manifests до та після, відновити в новий порожній каталог без мережі й запустити verifier. Він звіряє HEAD, усі refs, paths, modes, symlinks, file hashes, raw Git metadata, index, reflogs, tracked, untracked та ignored bytes і виконує `git fsck --full --strict` у копії. Додатково оператор звіряє унікальні зовнішні шляхи, ownership, ACL/xattrs, hardlinks, LFS payload і зовнішні залежності, якщо вони використовуються. Архівування з ACL/xattrs зберігає їх там, де це підтримує файлова система.
5. Перед майбутнім вилученням `.git` потрібні PASS перевірки відновлення, друга незалежна копія SHA-verified архіву або затверджений backup за політикою оператора, перевірка служб із п. 1 та окремий дозвіл оператора. Скрипти не видаляють checkout або metadata. Якщо виявлено Git alternates, linked worktree, submodule, partial clone, Git metadata symlink, неповний архів або fsck error, зупинити вилучення й включити залежні дані в backup. Не запускати repack/gc, щоб зробити пошкоджену копію придатною до перевірки.

Приклад для майбутнього backup. Встановити змінні на фактичні, перевірені шляхи. `backup` — новий приватний каталог на Windows; `restore` — ще не створений каталог на Linux filesystem WSL. Команди використовують уже відомий SSH host key. Підстановка `repo` призначена для звичайного абсолютного UNIX-шляху без лапок або shell-символів.

```bash
set -euo pipefail
set -o noclobber
# Встановити repo, backup, restore, tool перед запуском.
: "${repo:?confirmed Pi repo path}" "${backup:?new Windows backup dir}"
: "${restore:?new WSL restore path}" "${tool:?path to git_snapshot.py}"
[[ "$repo" =~ ^/[A-Za-z0-9_./-]+$ ]]
pi=ugvs2@192.168.110.60
ssh_opts=(-o BatchMode=yes -o StrictHostKeyChecking=yes -o UpdateHostKeys=no)
mkdir -m 700 -- "$backup"
ssh "${ssh_opts[@]}" "$pi" "python3 -B - snapshot '$repo'" < "$tool" > "$backup/source-before.json"
ssh "${ssh_opts[@]}" "$pi" "tar --acls --xattrs --sparse --numeric-owner -C '$repo' -cpf - ." > "$backup/checkout.tar"
ssh "${ssh_opts[@]}" "$pi" "python3 -B - snapshot '$repo'" < "$tool" > "$backup/source-after.json"
cmp "$backup/source-before.json" "$backup/source-after.json"
(cd "$backup" && sha256sum checkout.tar > checkout.tar.sha256 && sha256sum -c checkout.tar.sha256)
mkdir -m 700 -- "$restore"
tar --extract --file="$backup/checkout.tar" --directory="$restore" --same-permissions --no-same-owner --acls --xattrs
python3 -B "$tool" verify "$restore" "$backup/source-before.json"
```

Restore виконувати у відокремленому локальному Linux-каталозі без доступу до мережі. `tar` із цього прикладу призначено лише для власного щойно перевіреного backup. Неповні результати залишати для розбору й повторювати в новому каталозі. Не перезаписувати архів, із яким працює оператор.

## 3. Runtime-only передавання та preflight

Windows-side `storage/stage_runtime.py` перевіряє розмір, затверджений SHA-256 і форму sealed C/D ZIP. Вхід — той самий пакет, який приймає штатний installer, включно з мінімальними rollback і recovery матеріалами. Передавання не зачіпає Git, checkout, production roots або служби. Перевірки існуючих Stage B та C/D installer/rollback залишаються обов’язковими.

```powershell
python -B 'DAY 38/storage/stage_runtime.py' check <approved.zip> <bytes> <sha256>
python -B 'DAY 38/storage/stage_runtime.py' upload <approved.zip> <bytes> <sha256> --host ugvs2@192.168.110.60 --rollback-mib <measured-budget>
```

Це шаблони аргументів для майбутнього затвердженого пакета. У момент передавання приватний `~/.ugv-incoming` з режимом `0700` має вже існувати. Скрипт застосовує сувору SSH host-key перевірку, перевіряє доступне місце на inbox і двох production filesystems, пише в новий підкаталог, публікує файл після SHA-256 перевірки та робить readback. Неповне передавання лишається як `.partial`. Дефолтний запас **2 GiB** плюс ZIP, повний unpacked size і окремо заданий rollback budget — запропонована операційна межа. Перед installer повторно перевірити `df -h` і `df -i` для inbox, extraction, production roots і rollback workspace, бо вільне місце може змінитися. Stage B готувати за його чинним runbook, без копіювання Git checkout. Stage C/D використовує staging path як джерело затвердженого ZIP після допуску.

## 4. Запобігання повторному заповненню

- **Git.** Після backup і окремого допуску вилучити Git metadata з Pi, переконатися, що залишений runtime checkout не резолвиться як Git repository через батьківський або вкладений каталог. Прибрати Git checkout зі списку Remote-SSH workspaces і автоматизацій. Перевірити user/system timers, cron, pull/deploy units для `fetch`, `pull`, `repack`, `gc`, `maintenance`. Під час підготовки backup вимкнути Remote-SSH `git.autofetch` і Git integration для Pi. Як додатковий захист на виділеному обліковому записі застосувати `maintenance.auto=false` та `gc.auto=0`. Розреєструвати існуючий checkout з maintenance, а scheduler змінювати лише після звірки інших repo цього облікового запису. [VS Code background fetch](https://code.visualstudio.com/docs/sourcecontrol/repos-remotes) · [Git maintenance](https://git-scm.com/docs/git-maintenance) · [Git config](https://git-scm.com/docs/git-config)
- **VS Code і Codex.** Основний режим — Windows VS Code/Codex із plain OpenSSH для діагностики. Plain SSH не потребує VS Code Server. Якщо Remote-SSH справді потрібен, виділити діагностичному обліковому запису окремий volume з hard limit або файлову quota, наприклад **2 GiB** для server/extensions/cache на цьому volume, з обліком використовуваного місця перед оновленням. Тримати на Pi лише мінімальні погоджені extensions. Codex запускати на Windows; його cache, sessions і великі логи — поза Pi. Якщо віддалений Codex колись потрібен, застосовувати окремий лімітований volume/акаунт і враховувати журнали разом із cache. Старі server/cache файли перевірити за власником і активними процесами, а очищення погодити окремо. При недоступності або заповненні цього volume використовувати plain SSH. [Remote-SSH architecture](https://code.visualstudio.com/docs/remote/ssh) · [Remote-SSH server cleanup](https://code.visualstudio.com/docs/remote/troubleshooting)
- **Очікуване місце.** За наданими оцінками до **8,23 GiB** від `.git` і до **3,34 GiB** від окремого VS Code Server, разом до **11,57 GiB** після погоджених дій. **4,25 GiB** тимчасових packs враховуються всередині `.git`, якщо вони виміряні під його `objects/pack`. Величини checkout **12,65 GiB** і `.git` не додаються. Реальний результат залежить від актуального `du` та відкритих дескрипторів, і буде підтверджений `df` після операції.

## 5. Скрипти та фактична локальна перевірка

- [git_snapshot.py](storage/git_snapshot.py) — manifest checkout і звірка відновлення.
- [stage_runtime.py](storage/stage_runtime.py) — перевірка готового пакета та контрольоване передавання в inbox.
- WSL2 fixture — 53 paths, два refs, локальний commit, stage/worktree відмінності, untracked, ignored, symlink і повний `git fsck` після tar restore. Змінений untracked-файл відхилено.
- Синтетичний ZIP — успішний локальний check, receive, SHA-256 і readback. Відхилено неправильний SHA-256, короткий і надлишковий потоки, недостатнє місце й ZIP traversal. Збійні uploads не отримали фінального імені. SSH transport, production mounts і actual large restore в цьому завданні не перевірялися.

**Raspberry Pi modified — NO. Files deleted — NO.** Розрив із локальною Git-історією ще не виконано. Приватні backup-матеріали не публікуються. Звіт і два скрипти збережені в окремій гілці `feature/ugv-day38-pi-storage-permanent-fix`.

КІНЕЦЬ ЗВІТУ CODEX
