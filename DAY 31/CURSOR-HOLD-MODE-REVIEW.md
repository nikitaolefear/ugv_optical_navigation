# CURSOR | DAY 31

# Незалежний аналіз логіки HOLD → MANUAL

**Дата:** 2026-12-01  
**Cursor tip (база аналізу):** `099d633346a5cdcac015ac0c56f4219a31db0633`  
**Codex tip (подія):** `d2630d3` … **`9c4525d`** (`HOLD-MODE-ROOT-CAUSE.md`)  
**Жива подія:** 15:30:47 UTC HOLD/DISARMED → (≈15:40:17 FC reboot) → 15:59:15 UTC зафіксовано MANUAL/DISARMED; Owner PID 11354 безперервно; STOP latched; RELEASE/RESET blocked; `movement_allowed=false`; `tx_enabled=false`.  
**Обмеження:** лише офлайн; Pi read-only; serial не відкривався; журнали Pi **не** дублювались (рев’ю опублікованого протоколу Codex).

---

## 0. Встановлено vs лише в пакетах

| Компонент | Статус на момент події | Вплив на flight mode |
|---|---|---|
| HOLD-only launcher + drop-in | **Встановлено** (етап А) | Немає `SET_MODE`; лише `--brake-hold-only` |
| Owner `hold_runner` day30-4e59f5a | **Active** PID 11354 | Brake HOLD wire; bench HOLD send вимкнений |
| `check_hold_only.py` | Використаний о 15:30 | Read-only |
| Inhibit | Чинний | Політика RELEASE/руху, не режим FC |
| Live Lua `ugv_brake.lua` APPLY-only | На FC (`UGVB_SERVICE=0`, `APPLY_ONLY=1`) | Серво 94/95; у репо **немає** `vehicle:set_mode` |
| WEB MANUAL SERVICE / HMI / arbiter | **Не встановлено** (Б BLOCKED) | Не причина live-події |
| nginx bind `47160a8` | **Не встановлено** | Мережа; не режим FC |

---

## 1. Реально доступні шляхи HOLD → MANUAL

### 1.1 Owner / recovery (встановлено)

| Шлях | Механізм | Може виставити MANUAL? |
|---|---|---|
| `start_hold_only.py` → `os.execv(hold_runner … --brake-hold-only)` | Фіксований cmdline | **Ні** — немає SET_MODE |
| `BrakeLink` при `hold_only` | Завжди команда гальм HOLD (NAMED_VALUE / PWM apply) | **Ні** для flight mode |
| HoldBench / `hold_sender` | У Stage A `enable_bench_hold` відсутній | Навіть HOLD не шле; MANUAL не шле |
| ModeChange / navigation hold watchdogs | Прапорці не в cmdline recovery | **Ні** (не активні) |
| `check_hold_only` | Лише читає `pixhawk_mode == 4` | **Ні** |

**Висновок:** чинний встановлений Owner/recovery **не містить** writer’а `SET_MODE` → MANUAL. Одноразовий штатний SET_MODE HOLD був о 11:42 UTC (до recovery), не в вікні 15:30–15:59.

### 1.2 Lua (live APPLY-only)

Репозиторні `ugv_brake.lua` / `web_manual_command.lua` (пакет Б) не викликають `vehicle:set_mode`. Live SERVICE=0 — гальмівний APPLY. **Не підтверджено** як джерело MANUAL.

### 1.3 RC mode selection (FC ArduPilot Rover 4.7.x)

Історичний дамп `pixhawk_params_parked_20261102_160245.parm`:

- `MODE_CH = 8`
- `MODE1…MODE6 = 0` (усі позиції = **Manual**)
- `INITIAL_MODE = 0` (Manual після reboot)
- `FS_ACTION = 0` (Nothing), `FS_GCS_ENABLE = 0`, `FS_THR_ENABLE = 1`

За документацією Rover: канал `MODE_CH` задає flight mode; після RC failsafe з `FS_ACTION≠0` повернення керування йде через mode switch (часто Manual). При `FS_ACTION=0` failsafe **сам** режим не ставить, але **будь-яка переоцінка MODE_CH** при здоровому/відновленому RC з `MODE*=0` знову вимагає/тримає **Manual**.

`BrakeLink` для сервісного RC-профілю вже вважає `MODE_CH==8` **невалідним** (`BRAKE_RC_PROFILE_UNVERIFIED`) — архітектурне попередження про конфлікт CH8 гальм і mode channel. У HOLD-only цей профіль не використовується, але **FC параметри лишаються**.

**Для інциденту 15:40:** після reconnect Codex прочитав **`MODE_CH=6`**, `FS_ACTION=0` — історичний дамп `MODE_CH=8` **застарілий**. RC mode map **не** є підтвердженим writer’ом цієї події (пріоритет — reboot). Довгостроково mode channel усе одно варто тримати окремо від brake CH.

### 1.4 RC / throttle failsafe

З `FS_ACTION=0` — failsafe **не** перемикає в HOLD і **не** є прямим writer’ом Manual. Може бути **тригером** краю PWM на MODE_CH/CH8 при втраті/поверненні ELRS → повторна оцінка mode map → Manual.

### 1.5 GCS failsafe

`FS_GCS_ENABLE=0` історично — **неактивний**. Низька ймовірність, доки params не змінені.

### 1.6 MAVLink ззовні

USB `ttyACM1` — виключно Owner. Інший UART/GCS теоретично можливий; у протоколі Codex другий serial не відкривали, зовнішній SET_MODE Manual **не доведений**.

### 1.7 Перезапуск Pixhawk

**Підтверджений механізм цієї події.** Kernel: USB over-current ≈15:40:10 → disconnect → Pixhawk6C-BL → application ≈15:40:17. Owner `time_boot_ms` узгоджується з boot epoch ≈15:40:16.65. Після reconnect прочитано **`INITIAL_MODE=0`** → очікуваний boot у Manual. Owner PID 11354 / NRestarts=0 сумісний із reboot **лише FC**, не Owner.

### 1.8 WEB MANUAL (не встановлено)

Не аналізувати як фактичну причину без доказів install. Codex `9ef4d65`: етап Б BLOCKED.

---

## 2. Підтверджені vs непідтверджені причини

| Причина | Статус |
|---|---|
| Owner/recovery надіслав SET_MODE Manual | **Спростовано офлайн** (немає коду/шляхів) |
| STOP latch змусив Manual | **Спростовано** (latch з OWNER_START 15:30:24, до reboot) |
| Встановлений WEB MANUAL | **Спростовано** (не встановлено) |
| nginx / мережа | **Не релевантно** до flight mode |
| **FC reboot → `INITIAL_MODE=0` → MANUAL** | **ПІДТВЕРДЖЕНО як механізм** (Codex `9c4525d`; незалежно прийнято) |
| USB over-current → disconnect → reboot | **Сильна часова кореляція**; конкретний порт/кабель/ЖК **не** ідентифіковані |
| FC `MODE_CH` / RC failsafe як writer Manual у цьому вікні | **Послаблене**: після reconnect Codex прочитав `MODE_CH=6`, `FS_ACTION=0`; порожні RC channels на знімку; історії failsafe на момент reboot немає |
| Зовнішній GCS MAVLink Manual | **Не підтверджено** (немає журналу SET_MODE) |

### Незалежне рев’ю Codex `HOLD-MODE-ROOT-CAUSE.md` (`9c4525d`)

| Твердження Codex | Вердикт Cursor |
|---|---|
| Механізм: reboot FC → boot у MANUAL через `INITIAL_MODE=0` | **ACCEPT** — узгоджується з kernel USB BL/app, `time_boot_ms`, Owner PID NRestarts=0 |
| Першопричина reboot не встановлена; USB over-current — кореляція | **ACCEPT** |
| STOP незалежний і був до reboot | **ACCEPT** |
| Owner лишив блокування RELEASE/рух/TX при MANUAL | **ACCEPT** |
| Не міняти `INITIAL_MODE`/MODE/FS «замість» усунення reboot | **ACCEPT** — зміна стартового режиму не лікує USB/живлення |
| План: одна фізична зміна → один HOLD → ≥30 хв observe | **ACCEPT** (узгоджено з `CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md`) |
| DataFlash MODE ще недоступний через поточний API | **ACCEPT** як залишкова прогалина точності першого MANUAL frame |

**Оновлення пріоритетів фіксу:** для **цієї** події варіант A (MODE_CH) більше не перший; перший — фізичний USB/живлення (нижче, варіант E). Архітектурно MODE_CH≠brake CH лишається вартим окремого аудиту після стабілізації.

---

## 3. Вплив ELRS

- Контракт DAY 31: ELRS **обов’язковий лише в режимі RC**; для WEB / AUTO / HOLD-only гальм **ігнорується** (`elrs_loss_effect` → `IGNORE` поза RC).
- Відсутність фізично підключеного ELRS **не повинна** бути вимогою для WEB або AUTO.
- **Однак** на рівні ArduPilot, якщо `MODE_CH` лишається на RC-каналі (історично 8) і приймач/сигнал змінюється, FC може **сам** повернути Manual **поза** Owner. Це не «ELRS обов’язковий для WEB», а **конфлікт mode-channel із гальмівним CH8 / відсутнім стабільним RC**.

**Висновок:** ELRS не є обов’язковим для WEB/AUTO і **не** є підтвердженою причиною цієї події. Теоретичний вплив через FC RC mode map лишається для **інших** сценаріїв; тут домінують reboot FC + `INITIAL_MODE=0`.

---

## 4. STOP latch

| Питання | Відповідь |
|---|---|
| Чи STOP змінює flight mode HOLD↔Manual? | **Ні** у Stage A |
| Чи STOP є наслідком зміни режиму? | **Ні доказів**; latch уже був о 15:30 і лишився о 15:59 |
| Чи незалежний? | **Так** — програмний STOP / block RELEASE/RESET / `movement_allowed=false` ортогональні `custom_mode` |
| GPIO STOP | Вхід у latch; не SET_MODE |
| Втрата зв’язку / failsafe | Можуть латчити STOP (політика) **і/або** чіпати FC mode через RC map — різні шари |

**Не знімати STOP latch.** Повернення HOLD ≠ clear STOP.

---

## 5. Дефекти

| Тип | Вердикт |
|---|---|
| Баг у встановленому recovery/Owner, що пише Manual | **Не виявлено** |
| Архітектурний розрив: Stage A вимагає flight HOLD, але не утримує/моніторить його проти RC mode channel | **Так (дизайн)** — `check_hold_only` разовий; немає захисту від пізнішого FC Manual |
| Підтверджений живий дефект **коду** Owner/recovery для патча | **Ні** — патч ПЗ **не** готувати; потрібна фізична локалізація USB/ЖК |

Код **не змінювався** у цьому блоці.

---

## 6. Варіанти усунення (без нескінченного force-HOLD)

### Варіант E — фізичний USB / живлення Pixhawk (перший для цієї події)

| Поле | Зміст |
|---|---|
| Першопричина | Reboot FC (механізм Manual через `INITIAL_MODE=0`); усуває тригер reboot, не «лікує» mode map |
| Докази | Схема живлення/кабель/порт; one-change-at-a-time; відсутність повторних over-current у kernel під час 30+ хв |
| Зміни | Лише підозрілий фізичний компонент (напр. кабель) за окремим допуском/знеструмленням; **без** змін Owner/Lua/nginx/params на цьому кроці |
| WEB / RC / AUTO | Позитивно для всіх (стабільний FC link) |
| Ризики | Невірна локалізація; повернення дефектного кабеля під напругою |
| Приймання | Немає USB disconnect/over-current + стійкий HOLD (сценарій §7) |

### Варіант A — параметри FC (архітектурний / не перший для цього інциденту)

| Поле | Зміст |
|---|---|
| Першопричина | RC mode map *може* перетирати HOLD в **інших** сценаріях; для 15:40 reboot — не головне |
| Докази перед застосуванням | Окремий аудит після стабілізації USB; живі `MODE_CH` (зараз 6), `MODE1…6`, кореляція RC |
| Зміни | Mode channel ≠ brake CH8; не покладатись на зміну лише `INITIAL_MODE` як «фікс reboot» |
| WEB / RC / AUTO | WEB/AUTO виграють від передбачуваного mode; RC — явний окремий канал |
| Ризики | Паралельна зміна params маскує USB-проблему |
| Приймання | Окремий RC/mode тест **після** PASS варіанту E |

### Варіант B — спостережуваність Owner (не root-cause)

| Поле | Зміст |
|---|---|
| Першопричина | Не усуває; лише детектує drift `pixhawk_mode≠4` |
| Докази | Достатньо поточного інциденту |
| Зміни | Опційний alert/метрика в diagnostics; **без** авто SET_MODE loop |
| Ризики | Хибне відчуття «виправлено» |
| Приймання | Alert спрацьовує на індукованому Manual у стенді |

### Варіант C — одноразовий SET_MODE HOLD лише за допуском оператора

| Поле | Зміст |
|---|---|
| Першопричина | Не усуває; відновлює стан |
| Докази | Підтверджені фізичні умови + дозвіл |
| Зміни | Існуючий штатний HOLD sender (як о 11:42), **один** виклик; **заборонено** watchdog «вічно в HOLD» |
| Ризики | Повторний flip, якщо A не зроблено |
| Приймання | HOLD після команди + стабільність (сценарій §7) |

### Варіант D — `FS_ACTION=Hold` тощо

Лише якщо доведено, що потрібна failsafe-дія; при `MODE_CH`→Manual це **не** замінює варіант A. Окремий допуск.

**Заборонено:** механізм періодичного/нескінченного примусового HOLD.

---

## 7. Приймання стабільності HOLD (після виправлення)

**Мета:** незалежно підтвердити, що flight mode лишається HOLD/DISARMED без неочікуваного Manual.  
**Вікно:** мінімум **30 хвилин** безперервного спостереження.  
**Застереження:** 30 хв **не** доводять повну надійність на всі умови (RC plug/unplug, reboot, GCS, довгі прогони).

### Контроль (знімки ≥1/хв або еквівалент Owner API)

1. `pixhawk_mode == 4` (HOLD) увесь час  
2. DISARMED  
3. Heartbeat свіжий (вік у межах політики Stage A, орієнтир ≤1.5 с на знімках)  
4. Inhibit незмінний / довірений  
5. RELEASE blocked; немає активного permit  
6. `movement_allowed=false`  
7. `tx_enabled=false` (і `sent=0` якщо доступно)  
8. STOP latch: зафіксувати початковий стан; **не** вимагати зняття; неочікувана зміна latch — окремий запис  
9. Відсутність неочікуваної зміни режиму (будь-який ≠4 = подія)

### PASS / FAIL / ABORT

| Вердикт | Умова |
|---|---|
| **PASS** | 30 хв без mode≠4; пункти 2–7 виконуються на контрольних знімках; фізична ізоляція C/D збережена |
| **FAIL** | Будь-який неочікуваний Manual/інший mode; або зникнення блокувань RELEASE/руху/TX без допуску |
| **ABORT** | Втрата ізоляції/фіксації/STOP; підозра на рух; потреба операторського STOP; втрата Owner/serial аномалія |

Перед стартом вікна: один підтверджений HOLD/DISARMED після застосованого варіанта A (і за потреби C). nginx/етап Б поза цим сценарієм.

Детальний чекліст: `CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md`.

---

## 8. Координація з Codex

- Рев’ю `9ef4d65`: Stage B bundle OK офлайн; live BLOCKED через Manual — **узгоджено**.  
- Рев’ю `9c4525d` / `HOLD-MODE-ROOT-CAUSE.md`: механізм reboot→`INITIAL_MODE=0` — **ACCEPT**; USB over-current як точна першопричина — **OPEN**.  
- Cursor **не** повторив читання журналів Pi.  
- Далі: фізична локалізація USB/ЖК (варіант E) → один HOLD за допуском → ≥30 хв observe; без infinite HOLD loop; nginx `47160a8` не чіпати.

---

## 9. Статус сукупного етапу А

| Зріз | Статус |
|---|---|
| Технічний PASS 15:30 + фізичний APPLY | Історично валідний знімок |
| Актуальний сукупний PASS для Б | **BLOCKED** до стійкого HOLD після усунення тригера reboot (узгоджено з Codex) |
| Механізм HOLD→MANUAL | **ACCEPT** (FC reboot + `INITIAL_MODE=0`) |
| Першопричина reboot | **OPEN** (USB over-current кореляція) |

КІНЕЦЬ ЗВІТУ CURSOR
