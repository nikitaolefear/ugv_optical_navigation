# DAY 39 — EXCLUSIVE READBACK TOOL

Дата — 10.12.2026. **READY FOR OPERATOR EXECUTION — YES після окремого допуску.** Інструмент готовий до ручного запуску. Поточний фізичний стан, Pi runtime dependencies і живий serial шлях для цього завдання не перевірялися. HOLD acceptance залишається окремим допуском.

| Файл | SHA-256 |
| --- | --- |
| [exclusive_readback.py](readback/exclusive_readback.py) | `e45a8ef99d075580a0e084172d20b6e4f7dabc0cde0218082f17a747aae02cf5` |
| [hold_observer.py](readback/hold_observer.py) | `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12` |
| [Штатний recorder](../DAY%2031/integration/record_hold_stability.py) | `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be` |

## Що робить інструмент

- Перед зупинкою Owner перевіряє його boot-local HOLD-only / observe-only profile, active/running, sole serial ownership, свіже MANUAL/DISARMED, trusted inhibit, STOP latch, movement blocked, PWM 999/999, чинний RELEASE contract, ExternalNav TX off і journal cursor.
- Після зупинки вимагає MainPID=0 і порожній список власників від штатного helper. Відкриває лише канонічний Pixhawk6C if02, застосовує `flock` і `TIOCEXCL`, порівнює dev/inode/rdev і повторно вимагає sole ownership свого PID. Доступ тільки через один descriptor. Фактичний `ttyACM` визначається через by-id.
- До відправлення запитів вимагає новий HEARTBEAT джерела **1/1**, MANUAL/DISARMED. Передає тільки два `PARAM_REQUEST_READ` для `UGVB_APPLY_ONLY=1` і `UGVB_SERVICE=0` у межах 12 с serial read budget. Перевіряє джерело відповіді **1/1**, точний param ID і скінченне значення. Вхідний буфер очищається перед запитами. MAVLink PARAM_VALUE не має request nonce; перевірка спирається на джерело, ім’я, очищений буфер і час прийому. Серійний descriptor закривається через `finally`, навіть якщо налаштування або перевірка ексклюзивності не пройшли.
- Після readback, timeout, exception або SIGINT/SIGTERM/SIGHUP на етапі readback виконує штатне відновлення. Відновлює той самий systemd unit, перевіряє trusted inhibit і sole ownership. Якщо залишився socket, використовує тільки наявний довірений `clear-backend-sock`, який відхиляє активний listener. Після старту порівнює профіль Owner і serial identity з початковим знімком. Примусове завершення процесу, втрата живлення або повторний збій systemd потребують окремого restore-only. Втрата trusted inhibit зупиняє автоматичний старт.
- Після відновлення перевіряє 60 с від першої валідної вибірки. Контроль охоплює новий Owner PID, NRestarts, sole ownership, boot/cursor, спільне джерело FC uptime, heartbeat, MANUAL/DISARMED, PWM, inhibit, RELEASE contract і ExternalNav. Для PASS потрібні обидва маркери — `POST_RESTORE_60S_PASS` і `READBACK_PASS`. PASS фізичних гальм цей інструмент не встановлює.
- Windows mock tests пройшли для provenance, компіляції додатка до recorder, відсутніх або небезпечних RELEASE полів, джерел 2/1 та 1/2, стороннього param ID, точного кадру запиту, закриття descriptor після відмови exclusivity і restore/check після успіху, timeout, сигналу та помилки. Реальний Linux TTY, systemd, sudo, helper і обладнання не запускалися.

## Оператор — Windows PowerShell

Тільки після погодження окремого вікна. Почати з кореня worktree. Команда створює новий приватний inbox Pi для трьох малих файлів. Відомий SSH host key обов’язковий.

```powershell
$key = Join-Path $env:USERPROFILE '.ssh\id_ed25519'
$pi = 'ugvs2@192.168.110.60'
$sshArgs = @('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-i',$key)
$tool = 'DAY 39/readback/exclusive_readback.py'
$observer = 'DAY 39/readback/hold_observer.py'
$recorder = 'DAY 31/integration/record_hold_stability.py'
Get-FileHash -Algorithm SHA256 -LiteralPath $tool,$observer,$recorder
$inbox = (ssh @sshArgs $pi 'mktemp -d /home/ugvs2/ugv-readback.XXXXXXXX').Trim()
if ($LASTEXITCODE -ne 0 -or $inbox -notmatch '^/home/ugvs2/ugv-readback\.[A-Za-z0-9]+$') { throw 'Inbox creation failed' }
scp @sshArgs $tool $observer $recorder "${pi}:${inbox}/"
if ($LASTEXITCODE -ne 0) { throw 'Upload failed' }
$inbox
ssh -t @sshArgs $pi
```

## Оператор — у відкритому SSH-терміналі Pi

Підтвердити фізичну фіксацію платформи, ізоляцію VESC C/D, APPLY обох гальм, доступний STOP і окремий допуск Owner-down. Часове вікно повинно охоплювати відновлення. Ввести sudo password лише безпосередньо у цьому терміналі. Штатний helper ownership, helper stale-socket і Owner venv мають бути доступними. Якщо джерело stale-socket helper невідоме, розв’язати це до допуску.

```bash
read -r -p 'Вставте шлях inbox, показаний PowerShell: ' inbox
[[ "$inbox" =~ ^/home/ugvs2/ugv-readback\.[A-Za-z0-9]+$ ]] || exit 1
sudo -v || exit 1
sudo test -x /usr/local/libexec/ugv-pixhawk-owners || exit 1
sudo test -x /usr/local/libexec/ugv/clear-backend-sock ||
  sudo test -x /usr/local/libexec/ugv-day30/clear-backend-sock || exit 1
py=/opt/ugv-disarm/venv-owner/bin/python
sudo "$py" -EsB -c 'from pymavlink.dialects.v20 import ardupilotmega' || exit 1
work=$(sudo mktemp -d /var/tmp/ugv-readback-root.XXXXXXXX) || exit 1
for file in exclusive_readback.py hold_observer.py record_hold_stability.py; do
  sudo install -m 0600 -- "$inbox/$file" "$work/$file" || exit 1
done
sudo sha256sum -c <<EOF || exit 1
e45a8ef99d075580a0e084172d20b6e4f7dabc0cde0218082f17a747aae02cf5  $work/exclusive_readback.py
ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12  $work/hold_observer.py
38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be  $work/record_hold_stability.py
EOF
printf 'Root work directory for recovery: %s\n' "$work"
job=ugv-day39-exclusive-readback
sudo systemd-run --wait --unit="$job" --property=RuntimeMaxSec=240   --property=TimeoutStopSec=100 "$py" -EsB "$work/exclusive_readback.py" readback
sudo journalctl -u "$job.service" -b --no-pager
```

Транзієнтна служба продовжує cleanup при розриві SSH. Для погодженого припинення з іншої сесії використати `sudo systemctl stop ugv-day39-exclusive-readback.service`, потім перевірити journal. Після SIGKILL, незавершеного recovery або помилки restore повторно перевірити фізичні блокування та стан unit і виконати **restore-only**, без повтору параметрів. У новій сесії встановити `work` на точний root-каталог, надрукований вище, а `py` на той самий Owner venv.

```bash
sudo systemctl show ugv-day39-exclusive-readback.service -p ActiveState -p MainPID
sudo systemctl show ugv-hmi.service -p ActiveState -p MainPID -p NRestarts
# Лише після підтвердження, що readback unit більше не активний.
sudo "$py" -EsB "$work/exclusive_readback.py" restore-only
```

Restore-only теж перевіряє 60 с і не відправляє MAVLink. Якщо unit активний і потрібна лише повторна 60-секундна перевірка, використати `check-only`. Якщо відновлення не підтвердилось, зберегти фізичні блокування, журнал і передати оператору. Не робити повторних live readback автоматично.

## Наступний HOLD acceptance

Адаптер перевіряє SHA оригінального recorder, зберігає його journal/FC uptime/monotonic gates і додає до кожної вибірки явне підтвердження цих полів: web mode INACTIVE, blocker BRAKE_SERVICE_REQUIRED, traction ready false і reason BRAKE_HOLD_ONLY, reset false, STOP true, movement false, brake HOLD і жодного активного RELEASE timer. `permit` не використовується як доказ. Для Windows-запуску зберегти поруч із копією адаптера точний recorder з таблиці. Після окремого допуску та перевірки штатної Windows SSH identity запустити наступне з Windows:

```powershell
$dir = Join-Path $env:USERPROFILE 'Documents\UGV-Day39-secure-20261210\hold-preparation'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Copy-Item -LiteralPath 'DAY 39/readback/hold_observer.py','DAY 31/integration/record_hold_stability.py' -Destination $dir
$out = Join-Path $dir ("hold-2100-{0}.jsonl" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
python -B (Join-Path $dir 'hold_observer.py') ugvs2@192.168.110.60 $out --seconds 2100 --interval 2
$rc = $LASTEXITCODE
if (Test-Path -LiteralPath $out) { Get-FileHash -Algorithm SHA256 -LiteralPath $out }
if ($rc -ne 0) { throw "HOLD adapter exit $rc" }
```

Remaining blockers — окремий операторський допуск, live підтвердження preflight і свіжий параметричний readback. HOLD потребує окремого дозволу і підтвердженого переходу. Raspberry Pi modified — NO. Pixhawk modified — NO.
