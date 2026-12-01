# CURSOR | DAY 31

# Незалежний аналіз логіки HOLD → MANUAL

**Дата:** 2026-12-01  
**Cursor tip (база аналізу):** `099d633346a5cdcac015ac0c56f4219a31db0633`  
**Codex tip (подія):** `d2630d3` (MANUAL blocker) … `9ef4d65b8d29802ac3537fba7ea87082ef7f97f6`  
**Жива подія:** 15:30:47 UTC HOLD/DISARMED → 15:59:15 UTC MANUAL/DISARMED; Owner PID 11354 безперервно; STOP latched; RELEASE/RESET blocked; `movement_allowed=false`; `tx_enabled=false`.  
**Обмеження:** лише офлайн; Pi read-only; serial не відкривався; журнали Pi не дублювались.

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

**Ймовірність для інциденту:** **найвища серед гіпотез**, якщо живі params досі такі. **Не підтверджено** Dec 1 readback’ом (читались лише `UGVB_*`).

### 1.4 RC / throttle failsafe

З `FS_ACTION=0` — failsafe **не** перемикає в HOLD і **не** є прямим writer’ом Manual. Може бути **тригером** краю PWM на MODE_CH/CH8 при втраті/поверненні ELRS → повторна оцінка mode map → Manual.

### 1.5 GCS failsafe

`FS_GCS_ENABLE=0` історично — **неактивний**. Низька ймовірність, доки params не змінені.

### 1.6 MAVLink ззовні

USB `ttyACM1` — виключно Owner. Інший UART/GCS теоретично можливий; у протоколі Codex другий serial не відкривали, зовнішній SET_MODE Manual **не доведений**.

### 1.7 Перезапуск Pixhawk

`INITIAL_MODE=0` → boot у Manual. У 15:59 heartbeat age 0.356 с (свіжий); reboot у вікні **не доведений**. Низька–середня ймовірність без доказів boot/uptime FC.

### 1.8 WEB MANUAL (не встановлено)

Не аналізувати як фактичну причину без доказів install. Codex `9ef4d65`: етап Б BLOCKED.

---

## 2. Підтверджені vs непідтверджені причини

| Причина | Статус |
|---|---|
| Owner/recovery надіслав SET_MODE Manual | **Спростовано офлайн** (немає коду/шляхів) |
| STOP latch змусив Manual | **Спростовано** (latch лишився; режим змінився окремо) |
| Встановлений WEB MANUAL | **Спростовано** (не встановлено) |
| nginx / мережа | **Не релевантно** до flight mode |
| FC `MODE_CH=8` + усі `MODE*=Manual` + RC/ELRS край | **Провідна гіпотеза**, потребує живого PARAM readback |
| FC reboot → `INITIAL_MODE` | **Непідтверджено** |
| Зовнішній GCS MAVLink Manual | **Непідтверджено** |
| Зміна `FS_*` після дампу 2026-11-02 | **Невідомо** без свіжого param dump |

**Codex (`d2630d3` / `9ef4d65`):** зафіксував MANUAL blocker і заблокував сукупний PASS А / старт Б; **першопричину не опублікував**. Незалежне рев’ю узгоджується: причина відкрита; встановлений Stage A софт не виглядає writer’ом Manual.

---

## 3. Вплив ELRS

- Контракт DAY 31: ELRS **обов’язковий лише в режимі RC**; для WEB / AUTO / HOLD-only гальм **ігнорується** (`elrs_loss_effect` → `IGNORE` поза RC).
- Відсутність фізично підключеного ELRS **не повинна** бути вимогою для WEB або AUTO.
- **Однак** на рівні ArduPilot, якщо `MODE_CH` лишається на RC-каналі (історично 8) і приймач/сигнал змінюється, FC може **сам** повернути Manual **поза** Owner. Це не «ELRS обов’язковий для WEB», а **конфлікт mode-channel із гальмівним CH8 / відсутнім стабільним RC**.

**Висновок:** ELRS не є обов’язковим для WEB/AUTO; від’єднаний ELRS **може** сприяти HOLD→Manual **лише через FC RC mode map**, не через Owner HOLD-only.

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
| Підтверджений живий дефект коду для патча | **Ні** — без свіжих `MODE_CH`/`MODE*`/`FS_*`/`INITIAL_MODE` патч коду **не готувати** |

Код **не змінювався** у цьому блоці.

---

## 6. Варіанти усунення (без нескінченного force-HOLD)

### Варіант A — параметри FC (рекомендований перший кандидат)

| Поле | Зміст |
|---|---|
| Першопричина | RC mode map перетирає GCS/штатний HOLD |
| Докази перед застосуванням | Виключний read-only: `MODE_CH`, `MODE1…6`, `INITIAL_MODE`, `FS_ACTION`, `FS_THR_*`, `FS_GCS_*`, кореляція CH8/RC з моментом flip |
| Зміни | Напр. `MODE_CH=0` (вимкнути RC mode switch) **або** окремий вільний канал; щонайменше одна позиція = Hold; **не** тримати всі MODE*=Manual при активному MODE_CH на CH8. Узгодити з майбутнім RC/WEB (CH8 = гальма, не mode) |
| WEB / RC / AUTO | WEB/AUTO виграють (стабільний HOLD без ELRS). RC потребує явного mode channel ≠ brake CH8 |
| Ризики | Помилковий param write; втрата зручного RC mode switch до правильного каналу |
| Приймання | Після одного HOLD: 30 хв без неочікуваного Manual; RC (якщо увімкнений) не б’є mode через CH8 |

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
- Першопричина в Codex **ще не опублікована** — Cursor не дублює читання журналів Pi.  
- Наступний крок Codex (коли допустять): read-only params mode/FS + кореляція з телеметрією RC; без авто force-HOLD loop.  
- nginx пакет `47160a8` — **не чіпати** в цьому епізоді.

---

## 9. Статус сукупного етапу А

| Зріз | Статус |
|---|---|
| Технічний PASS 15:30 + фізичний APPLY | Історично валідний знімок |
| Актуальний сукупний PASS для Б | **BLOCKED** до стійкого HOLD (узгоджено з Codex) |
| Незалежний вердикт Cursor по root-cause | **OPEN** — провідна гіпотеза MODE_CH/RC map |

КІНЕЦЬ ЗВІТУ CURSOR
