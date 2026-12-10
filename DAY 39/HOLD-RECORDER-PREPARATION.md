# DAY 39 — HOLD RECORDER PREPARATION

Дата — 10.12.2026.

**READY FOR HOLD ADMISSION — NO.** Pixhawk у MANUAL/DISARMED. Свіжі `UGVB_APPLY_ONLY` і `UGVB_SERVICE` через Owner API не підтверджені. Поточний RELEASE blocker зафіксовано, але старе поле `permit` відсутнє, і для допуску потрібне погоджене трактування чинної схеми. HOLD transition і HOLD acceptance не запускались.

## Recorder і provenance

Recorder — `DAY 31/integration/record_hold_stability.py`. Остання зміна файла в доступній історії — `24953dbfb010ff59e744ff7a54ab8060ae2d0da5`. Git blob — `555cd831038e0b1e8bfc00b6f207585bb47d69ab`. SHA-256 файла — `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be`, побайтово збігається з копією в прийнятому Stage B `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`. Курсор додано в `7933181910e4fc8a341f26ea23d71283f2bba8d6`. Зміни recorder для цього завдання не потрібні й не вносилися.

Перевірені документи — [HOLD-STABILITY-PREFLIGHT](../DAY%2032/HOLD-STABILITY-PREFLIGHT.md) (`fc0845006ad2267110f2772a6e4e9ec5eba1ece9`), [DAY 32 checkpoint](../DAY%2032/CODEX-CHECKPOINT.md) (`10b73abcbdfce683c5c2a7ccb8be336aa1d73d34`), [Post-POWER1 runbook](../DAY%2036/POST-POWER1-EXECUTION-RUNBOOK.md) (`c14850738c335dda2f524455f383e18b403ceb18`).

| Критерій | Підтримка recorder |
| --- | --- |
| Kernel journal cursor і USB | Перекривні вибірки, перевірка boot ID, точного попереднього cursor, порядку й цілісності покриття. Відстежує over-current, disconnect, reset USB device, re-enumeration і bootloader. |
| FC uptime і HEARTBEAT | ATTITUDE і RC_CHANNELS, перевірка регресу на спільному джерелі між сусідніми знімками. HEARTBEAT ≤1,5 с, відсутність heartbeat reason. |
| HOLD та інші захисти | Потрібні mode 4, DISARMED, STOP true, movement false, trusted inhibit, свіжі PWM 999/999. Фізичні гальма потребують підтвердження оператора. |
| ExternalNav | Кожна вибірка читає loopback `/api/externalnav`, вимагає `tx_enabled=false` і `sent=0`. `nav_bench_tx`, pose freshness та camera health не є gates цього recorder. |
| RELEASE blocking | Перевіряє `brake_release=HOLD`, `release_blocker=BRAKE_SERVICE_REQUIRED`, web mode INACTIVE, відсутність активних таймерів і старе `permit` через `get()`. Відсутній ключ і явний JSON null зливаються в `None`. Recorder PASS сам по собі не дає незалежного доказу permit за поточної схеми. |
| Owner PID / NRestarts | Логує PID у кожній вибірці та зупиняється при зміні. `NRestarts` не збирається штатним recorder. Знімки unit до і після вікна є окремою перевіркою. |
| Тривалість | `--seconds 2100`, час Windows `time.monotonic()` від першої валідної вибірки. Прогалина понад 10 с завершує прогін FAIL. |

Поточний API явно повідомив `BRAKE_SERVICE_REQUIRED`, INACTIVE, HOLD і null для наявних таймерів. Це підтверджує заявлений blocker у момент знімка. `permit` відсутній, його стан **UNKNOWN**. До HOLD admission погодити чинний контракт RELEASE blocking і спосіб його перевірки протягом вікна. Не підставляти вигаданий `permit` і не трактувати таймери як заміну відсутньому полю.

## Read-only preflight

Один короткий Windows SSH sample, 10.12 близько 16:00 за Києвом. Використано фактичний identity path `C:\Users\user\.ssh\id_ed25519` у Windows. У шляху із завдання пропущено роздільник перед `.ssh`. BatchMode, IdentitiesOnly, StrictHostKeyChecking залишалися активними. Діагностика читалася з наявних GET на loopback Pi, без другого serial connection. До штатної одноразової вибірки додано read-only unit state й перевірку наявності поля permit; файли Pi не створювались.

- Owner active/running, PID **955**, NRestarts **0**, sole serial owner підтверджено. Журнал поточного boot читається, cursor отримано. Один знімок не підтверджує проходження всього інтервалу.
- HEARTBEAT **0,565 с**. FC uptime за ATTITUDE **3810644 мс**, за RC_CHANNELS **3810664 мс**. Mode **MANUAL (0)**, **DISARMED**.
- STOP true, movement false, trusted inhibit true, `reset_available=false`, fresh PWM **999/999**, release blocker **BRAKE_SERVICE_REQUIRED**.
- ExternalNav `tx_enabled=false`, `sent=0`, `nav_bench_tx=false`, `pose_fresh=true`, pose age **0,058 с**, fault=false, alignment_verified=false.
- Owner параметри `UGVB_APPLY_ONLY` і `UGVB_SERVICE` не дали свіжих значень за штатним правилом `age_s ≤ 30`. Обидва **UNKNOWN**.
- Приватний Windows результат — `C:\Users\user\Documents\UGV-Day39-secure-20261210\hold-preparation\preflight-20261210T140021Z.json`, SHA-256 `16b9d2a9ebdfb1bfb5746a0f2334a9173f9864c2623dfe8eb18442e33abebc90`. Можливість Windows-запису підтверджена.

Operator evidence для окремого 35MIN POST-POWER1 USB STABILITY — **PASS**, 2100,080 с, 1681/1681, over-current/disconnect/reset 0/0/0, FC reboots 0, HEARTBEAT max 0,970 с. Це відбулося в MANUAL/DISARMED. FULL POWER1 ACCEPTANCE лишається **UNKNOWN**, бо ExternalNav не включався до всіх попередніх вибірок.

## Brake parameter readback і майбутня команда

Перший вибір — вже опубліковані свіжі параметри зі штатного Owner `GET /api/owner-diagnostics`. Підтвердженого read-only способу змусити чинний Owner оновити обидва параметри без окремого вікна немає. Якщо обидва значення залишаться UNKNOWN, для нового readback потрібне погоджене **exclusive service window** за [DAY32 процедурою](../DAY%2032/HOLD-STABILITY-PREFLIGHT.md) та [DAY35 readback record](../DAY%2035/READBACK-LUA-REPORT.md).

У майбутньому вікні оператор окремо допускає Owner-down (попередній допуск DAY35 був до 5 хвилин), підтверджує фізичну фіксацію платформи, ізоляцію тяги C/D, APPLY кожного гальма, доступний STOP, DISARMED, inhibit, release blocking і готовність штатного відновлення Owner. Погоджена послідовність після зупинки Owner — підтвердити MainPID=0 і відсутність власників serial через штатний helper, використати єдиний виключний канал Pixhawk if02 (перевірити фактичний ACM, не відкривати if00), отримати свіжий HEARTBEAT і виконати лише штатні read-only parameter requests із перевіркою джерела та імені відповіді. Очікуються APPLY_ONLY=1, SERVICE=0, за процедурою також фіксується INITIAL_MODE та read-only Lua inventory/SHA, якщо охоплені допуском. Закрити канал, відновити Owner штатним способом і повторно перевірити sole ownership та всі захисти. Передчасно припинити за втрати зв’язку, ARM, зміни захистів, появи іншого serial owner, USB over-current або FC reboot. Будь-які відхилення від штатного повернення Owner передати оператору окремо. Це вікно не відкривалося.

Після свіжого readback, підтвердження штатного RELEASE контракту, окремо погодженого переходу до HOLD і `ready=true` від чинного checker на цьому boot оператор окремо допускає 2100-секундне вікно. Для recorder зберегти на Windows початковий kernel journal cursor, unit PID/NRestarts до й після та безперервний журнал до фінального snapshot. Для recorder, який викликає `ssh` сам, попередньо звірити Windows OpenSSH host/identity config для `192.168.110.60` під цим користувачем. Він сам задає BatchMode і StrictHostKeyChecking. `IdentitiesOnly=yes` і `IdentityFile` мають бути в host-specific config, якщо потрібна та сама ідентичність, що в preflight.

```powershell
$dir = Join-Path $env:USERPROFILE 'Documents\UGV-Day39-secure-20261210\hold-preparation'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$out = Join-Path $dir "hold-2100-$stamp.jsonl"
python -B "DAY 31/integration/record_hold_stability.py" ugvs2@192.168.110.60 $out --seconds 2100 --interval 2
$result = $LASTEXITCODE
if (Test-Path -LiteralPath $out) { Get-FileHash -Algorithm SHA256 -LiteralPath $out }
if ($result -ne 0) { throw "HOLD recorder ended with exit code $result" }
```

Missing dependencies — помилок збору у preflight не було. Відсутні докази для допуску перелічені вище. На Raspberry Pi Git-операцій не було. Raspberry Pi modified — NO. Pixhawk modified — NO. HOLD transition — NOT RUN. HOLD ACCEPTANCE — NOT RUN.
