# DAY43 — Стендовий Motor Test через Mission Planner

Статус: **БЛОКЕР штатного дозволу тяги. Ліміти команд оновлено (15%/5s); duty abort ±0.02 збережено. Рампу C/D не виконували.**  
Гілка: `feature/ugv-day43-vesc-commissioning`. Boot `3a16863c-1c07-436b-8b0e-2325415dd751`.

## Блокер: штатний дозвіл тяги для реального VESC оберту

### Актуальний зріз (після restore C/D)

| Поле | Значення |
| --- | --- |
| Owner | HOLD-only, sole `/dev/ttyACM1` |
| Гальма | APPLY **999/999** |
| `stop_latch` | `true` |
| Armed | **DISARMED** |
| RTData | FRESH L/R, RPM≈0, fault=0, V≈64 V |
| Bench MT | `enabled=false` (HOLD-only) |

### Що оновлено в коді (без live рампи)

| Ліміт | Було | Стало |
| --- | --- | --- |
| `BenchMotorTest.MAX_THROTTLE_PCT` | 5% | **15%** (стеля команди) |
| `MAX_DURATION_S` | 1 s | **5 s** |
| Abort за фактичним VESC \|duty\| | (раніше ширше в runner) | **±0.02 (±2%) — не обходити** |
| Рампа (кандидат) | — | `5→7→10→12→15%` у `run_motor_ramp_cd.py` |

**Сумісність 15% vs duty ±0.02:** вища стеля throttle **не** дозволяє перевищити виміряний \|duty\| 0.02. При штатному дозволі тяги рампа зупиняється / аварійно APPLY, якщо \|duty\|>0.02. Поки VESC не відповідає, 15%/5s лише в константах.

### Конкретний блокер

`TRACTION_PERMISSION_BLOCKER`

Встановлений `ugv_brake` STOP cutoff: `tick_cutoff()` **кожен тік** викликає `request_cutoff()` (HOLD+DISARM, `cutoff_latched=true`) — на дроті **немає permit-значення**. WEB MANUAL (`UGVB_SERVICE=3`) додатково кожен тік робить `hold_throttle()` → `set_steering_and_throttle(0,0)`.

Наслідок: `DO_MOTOR_TEST` через Owner може мати TX `ok` (як у циклі 5%/1s), але **фактичний VESC duty/RPM лишаються ≈0**. Штатного bench/service механізму «дозволити тягу до VESC» при збереженому fail-closed cutoff **немає** без зміни семантики cutoff (новий механізм / обхід) — це заборонено цим допуском.

Не імпровізувалось: вимкнення cutoff, STOP RESET як обхід, ARM поза процедурою, нова архітектура.

Кандидат рампи (не запускати до окремого дозволу тяги): `DAY 43/drive_setup/candidate/run_motor_ramp_cd.py`

---

## Попередній результат: Motor Test C/D після фізичного RELEASE

### Передумови (підтверджено)

| Поле | Значення |
| --- | --- |
| Оператор L/R | **обидва гальма фізично відпущені** |
| PWM перед C/D | **2000/2000** RELEASE, KEEP alive, sole ACM1, DISARMED |
| Lua | `ugv_brake_service3` SHA256 `216f7a52…`, `UGVB_SERVICE=3` |
| Cutoff | **збережено** (`UGVSTOPC1` / S3SRC1) |

### Motor Test C — LEFT (SERVO2 / VESC ID=2 / Test Motor C)

| Поле | Значення |
| --- | --- |
| Команда | `DO_MOTOR_TEST` instance=3, throttle **5%**, duration **1.0 s** |
| TX | `ok=true`, `sent_at` прийнято Owner sole FD |
| PWM під час тесту | **2000/2000** RELEASE |
| Peak L (ID=2) | RPM **0.0**, \|duty\|≈**0.0006**, I_mot=**0**, I_batt=**0**, V≈**63.9 V**, fault=**0** |
| Peak R (ID=1) | RPM **0.0**, \|duty\|≈**0.0003**, I=**0**, V≈**64.2 V**, fault=**0** |
| Зупинка | RPM≈0 з обох сторін; stop_delay≈**0.71 s** після кінця 1 s cmd |
| Аварія | немає |

### Motor Test D — RIGHT (SERVO3 / VESC ID=1 / Test Motor D)

| Поле | Значення |
| --- | --- |
| Команда | `DO_MOTOR_TEST` instance=4, throttle **5%**, duration **1.0 s** |
| TX | `ok=true` |
| PWM під час тесту | **2000/2000** RELEASE |
| Peak L (ID=2) | RPM **0.0**, \|duty\|≈**0.0008**, I=**0**, V≈**63.9 V**, fault=**0** |
| Peak R (ID=1) | RPM **0.0**, \|duty\|≈**0.0004**, I=**0**, V≈**64.1 V**, fault=**0** |
| Зупинка | RPM≈0 з обох сторін; stop_delay≈**0.73 s** |
| Аварія | немає |

**Висновок C/D:** штатний Owner `DO_MOTOR_TEST` відправлений; фізичного оберту коліс **немає** (RPM≈0, \|duty\|≪5%). Найімовірніше тяга лишається заблокована STOP cutoff / DISARMED (cutoff **не** відключався за допуском). Гальма під час тестів лишались RELEASE 2000/2000.

Сирий звіт: `DAY 43/drive_setup/candidate/day43-motor-cd-result.json`  
Скрипт: `DAY 43/drive_setup/candidate/run_motor_cd_after_release.py`

### Фінальний захищений стан (після C/D)

| Поле | Значення |
| --- | --- |
| Owner | sole `/dev/ttyACM1`, **HOLD-only** (`--brake-hold-only`, isolated drop-in знято) |
| Режим | HOLD / custom_mode 4, **DISARMED** |
| STOP latch | `true` |
| Гальма | APPLY **999/999** |
| `movement_allowed` | `false` |
| WEB | `BRAKE_SERVICE_REQUIRED` / mode `INACTIVE` |
| `UGVB_SERVICE` | **0**, `UGVB_APPLY_ONLY` **1** + scripting restart |
| RTData | FRESH; RPM≈0; fault=0; sole=true |

VESC config не змінювалась. Другий serial не відкривався. Cutoff не відключався.

---

## Попередній результат: live Lua SERVICE=3 + service RELEASE

### Встановлений код

| Поле | Значення |
| --- | --- |
| Кандидат | `DAY 43/lua_consumer/ugv_brake_service3.lua` |
| SHA256 | `216f7a5217d51dd941d179bfe6fb11b7398d7204a0c3b8156154587cea307cd1` |
| Зміст | DAY43 cutoff (`UGVSTOPC1`) + WEB MANUAL `UGVB_SERVICE=3` / `UGVWEBMAN1` (без modules/require); без `&` (luac5.1 OK); hold_auth/permit/rx leases; DAY31 HOLD/RESET/KEEP drain |
| Autoload | лише `/APM/scripts/ugv_brake.lua` (другий autoload не створювався) |

### Backup / rollback

| Поле | Значення |
| --- | --- |
| Local backup | `/var/lib/ugv-day43-service3-lua/pixhawk-original.lua` |
| Original SHA256 | `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8` |
| Remote FC backup | `/APM/scripts/ugv_brake.lua.svc3-3f7af418.bak` |
| Pre-swap SHA256 | `1b43d81efa18bd602361ce0e480788d63def80175fe5a9fef8565cb90e4a48b5` |
| Meta | `/var/lib/ugv-day43-service3-lua/install-meta.json` |

Rollback: MAVFTP restore з local/remote backup + scripting restart (Exclusive serial / stop Owner).

### Lua у захищеному стані (після install, до SERVICE=3)

- HOLD / DISARMED, `stop_latch=true`, PWM **999/999**, sole ACM1  
- STATUSTEXT: `UGVB_HOLD_RX APPLY_ONLY` (немає `Invalid UGVB_SERVICE`)  
- Cutoff збережено (`UGVSTOPC1` / `request_cutoff` / тяга 0)

### Service RELEASE

1. WEB MANUAL Owner + PARAM_SET `UGVB_SERVICE=3`, `UGVB_APPLY_ONLY=0` + scripting restart  
2. Чекати STATUSTEXT `UGVB_HOLD_RX WEB_MANUAL` (Lua `last_hold` свіжий) перед RELEASE  
3. `BENCH_READY` → RELEASE REQUESTED + KEEP  
4. PWM після RELEASE: **servo5=2000, servo6=2000**, `brake_command=RELEASE`; STATUSTEXT `UGVB_REL_RX WEB_MANUAL`  
5. `stop_latch=true`, DISARMED, `movement_allowed=false`, sole serial  
6. KEEP lease активний (`keep_pid=249939`) — **чекаємо оператора**

### Запит фізичного підтвердження

**Операторе, підтвердіть фізично:**
1. **ЛІВЕ** гальмо відпущене?
2. **ПРАВЕ** гальмо відпущене?

Motor Test C/D **не** запускати до цього підтвердження.

---

## Попередній блокер (історія): STOP RESET vs старий FC Lua

### Як усунуто / що з’ясовано щодо конфлікту STOP RESET vs RELEASE

| Шлях | Факт |
| --- | --- |
| Owner `production.reset` (STOP RESET) | **недоступний** у WEB MANUAL: `--brake-hold-only` не реєструє `STOP_RESET`; `reset_available=false` через `NATIVE_ELRS_INTERLOCK_UNVERIFIED` + `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED` + `BRAKE_HOLD_ONLY` (немає hardwired interlock I/O). Cutoff **не** відключався. |
| WEB MANUAL design | **вимагає** `stop_latch=true` (аварійний програмний STOP лишається). Lua STOP знімається дротом `RESET_RELEASE` + arbiter `stop=false`, не очищенням Owner latch. |
| Live FC Lua | `/APM/scripts/ugv_brake.lua:291` — `assert(service == 0\|1\|2)` → **`Invalid UGVB_SERVICE`** при `UGVB_SERVICE=3`. Це cutoff-era Lua (DAY42/43), без WEB MANUAL (`UGVWEBMAN1`). |
| Наслідок | Після PARAM_SET SERVICE=3 + `MAV_CMD_SCRIPTING` restart Lua падає; Owner WEB MANUAL/RELEASE/KEEP працюють, але **PWM лишається 999/999**. |

Cutoff код **не** відключався. Міжблокування **не** обходились. Motor Test / ARM **не** виконувались.

### Що змінено в Owner (мінімально)

| Компонент | Зміна |
| --- | --- |
| `bench_motor_test.py` | +gated `SCRIPTING_RESTART` (`MAV_CMD_SCRIPTING` 42701/param1=3) через sole FD |
| `hold_runner.py` | +`/api/bench/scripting-restart`, `/api/bench/stop-reset-status`; UUID brakes dashed |
| service drop-in | тимчасово `VESC_ISOLATED_WEB_MANUAL`; **після блокера знято** → HOLD-only |
| nginx POST brakes | лишається увімкненим (з попереднього кроку) |

Кандидати: `run_stop_clear_release.py`, `restore_after_lua_blocker.py`, оновлені `bench_motor_test.py` / `live_hold_runner.py`.

### Виконаний порядок (цей крок)

1. service Owner WEB MANUAL увімкнено (sole ACM1)  
2. Зафіксовано Owner STOP RESET blockers (`reset_available=false`, `stop_reset_registered=false`)  
3. PARAM_SET `UGVB_SERVICE=3`, `UGVB_APPLY_ONLY=0` — ok  
4. Scripting restart — команда прийнята; STATUSTEXT: **`Lua: ... Invalid UGVB_SERVICE`**  
5. Owner `BENCH_READY` → RELEASE `REQUESTED` + KEEP — ok  
6. PWM **залишився 999/999** → APPLY + `UGVB_SERVICE=0` + scripting restart + HOLD-only restore  

### Стан гальм після «RELEASE»

| Поле | Значення |
| --- | --- |
| servo5 / servo6 | **999 / 999** (APPLY) |
| `brake_command` | APPLY |
| Owner phase | була `BENCH_RELEASE` при KEEP, без механічного ефекту |

Фізичне підтвердження L/R **не запитується** — відпускання не відбулось.

### Аварійний STOP у service

| Шлях | Статус |
| --- | --- |
| Програмний | Owner `stop_latch` **тримався true** увесь час; GPIO17 → cancel_service/APPLY/`latch_for_brake` лишається в WebManual; cutoff код не відключався |
| Фізичний | незалежний power-cut; оператор уже підтверджував раніше (не ретестувався) |

### Фінальний захищений стан (після restore)

| Поле | Значення |
| --- | --- |
| Owner | sole `/dev/ttyACM1`, **HOLD-only** (isolated drop-in знято) |
| Режим | HOLD / **DISARMED** |
| STOP latch | `true` |
| Гальма | APPLY **999/999** |
| `movement_allowed` | `false` |
| WEB | `BRAKE_SERVICE_REQUIRED` / mode `INACTIVE` |
| `UGVB_SERVICE` | повернуто **0** + scripting restart |

Другий serial не відкривався. VESC config не змінювалась. Довільний MAVLink/CAN TX не відкривався. Motor Test/ARM не виконувались.

### Наступний потрібний допуск (не виконано)

Щоб фізичний RELEASE став можливим штатно: FC Lua з підтримкою `UGVB_SERVICE=3` / `UGVWEBMAN1` (пакет DAY31/41 WEB MANUAL) + scripting restart, **без** відключення cutoff коду на Owner і **без** очищення Owner `stop_latch` у WEB MANUAL.

## Попередній цикл Motor Test C/D (історія; фізичного оберту не було)

1. service WEB MANUAL → PARAM_SET → RELEASE API REQUESTED → Motor Test C/D TX → RPM≈0 → HOLD-only  
2. PWM під «RELEASE» лишався 999/999 (тоді ще без Lua restart; зараз уточнено блокер FC Lua SERVICE=3).

## 0. Підтвердження оператора (передумови)

| № | Підтвердження | Статус |
| --- | --- | --- |
| 1 | Програмний STOP перевірений | підтверджено оператором |
| 2 | Фізичний STOP перевірений | підтверджено оператором |
| 3 | Ровер зафіксований, колеса вивішені, оператор поза зоною | підтверджено оператором |
| 4 | Motor Test із живленням VESC у стендовому service | допущено; команди TX виконані |
| 5 | sudo | OK |
| 6 | Фізичний оберт C/D | **НЕ досягнуто** (гальма лишились APPLY через cutoff) |

## 1. Короткий зріз захистів (read-only)

Без аудитів. Live команд не було.

| Поле | Значення |
| --- | --- |
| Boot | `3a16863c-1c07-436b-8b0e-2325415dd751` |
| Owner | sole `/dev/ttyACM1`, PID `137684` |
| Режим | HOLD / custom_mode `4`, **DISARMED** |
| STOP latch | `true`, `reset_available=false` |
| GPIO17 contact | `RELEASED` (FRONT) |
| Гальма | APPLY `999/999` FRESH, `brake_release=HOLD`, CH8=`999` |
| Owner argv | `--brake-hold-only` **є**; `--isolated-brake-cycle` **немає**; `--externalnav-observe-only`; `--first-motion-traction` |
| Traction readiness | `ready=false`, reason `BRAKE_HOLD_ONLY` |
| WEB brake | `release_blocker=BRAKE_SERVICE_REQUIRED`, mode `INACTIVE` |
| Persist cutoff | `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0`, `live_motion=BLOCKED` |
| Lua | свіжий `UGVB_HOLD_RX APPLY_ONLY` (UGVB_* у diagnostics = null) |
| RTData | FRESH L ID=2 / R ID=1; RPM≈0; fault=0; струм≈0 |
| `movement_allowed` / `motion_permitted` | `false` / `false` |
| `drive_control_activated` | `false` |

Фізичний STOP ріже живлення всього ровера. Програмний STOP: GPIO17 → Pi → Owner → brake APPLY.

## 2. Що гарантує ізоляцію тяги зараз

Програмно (цей зріз):

- **HOLD / DISARMED**
- **ExternalNav observe-only** (TX OFF для ExternalNav)
- **`--brake-hold-only`** → тяга не ready (`BRAKE_HOLD_ONLY`)
- STOP latch + persist cutoff: `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0`
- `movement_allowed=false`, `motion_permitted=false`, `drive_control_activated=false`
- Motor Test / ARM / моторні команди **не** виконуються
- RTData: RPM≈0, |duty|≈0, fault=0
- Owner sole serial; другого serial owner немає

Фізично (оператор): платформа зафіксована; колеса вивішені; незалежний фізичний STOP доступний.

Примітка: у cmdline є `--first-motion-traction`, але live тяга все одно заблокована HOLD-only / STOP / cutoff / DISARMED. Для одного RELEASE це не відкриває Motor Test.

## 3. Підготовлено БЕЗ live змін

Перевірено offline candidate (не встановлений):

- `DAY 43/drive_setup/candidate/ugv-hmi.bench-service.conf.candidate`  
  — знімає `--brake-hold-only`, додає `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL` + boot-id
- `DAY 43/drive_setup/candidate/bench_motor_test_owner_notes.md`

Документовано порядок service RELEASE і блокери.  
**Не** виконувалось: daemon-reload, restart Owner, STOP RESET, PARAM_SET, RELEASE.

## 4. Мінімальний набір live змін для одного RELEASE

Усі три пункти **обов’язкові** для штатного WEB RELEASE без обходу захистів:

| # | Live зміна | Потрібна? | Чому |
| --- | --- | --- | --- |
| 1 | **STOP RESET** штатним Owner | **ТАК** | `stop_latch=true`; інакше після service буде `BRAKE_STOP_RESET_REQUIRED`; cutoff не відпустить APPLY |
| 2 | Owner profile: зняти `--brake-hold-only` + додати `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL` + `--functional-brake-boot-id 3a16863c-…` | **ТАК** | зараз `BRAKE_HOLD_ONLY` + `BRAKE_SERVICE_REQUIRED` |
| 3 | **PARAM_SET** `UGVB_APPLY_ONLY=0` і `UGVB_SERVICE` для WEB MANUAL (типово service=3) | **ТАК** | Lua `UGVB_HOLD_RX APPLY_ONLY`; без зняття APPLY_ONLY RELEASE не відкриється |
| 4 | Один штатний **RELEASE** (WEB) | **ТАК** (мета кроку) | лише після 1–3 і підтвердження ізоляції тяги |
| — | Motor Test / ARM | **НІ** | зараз заборонено |

Без конкретного допуску на пункти 1–3 агент **зупиняється**. Повідомлення «підготовка service + один RELEASE» **не** є допуском на STOP RESET / Owner / PARAM_SET.

## 5. Після допущеного RELEASE

1. Залишити тягу ізольованою (не ARM, не Motor Test, не TX traction).
2. **Запросити фізичне підтвердження** оператора: ліве гальмо відпущене; праве гальмо відпущене.
3. Зафіксувати PWM/команду RELEASE vs фізичний огляд.
4. Далі — лише за новим допуском (Motor Test окремо). За потреби APPLY одразу після підтвердження L/R, якщо так скаже оператор.

## 6. Адресація Motor Test (на майбутнє; зараз не запускати)

| Сторона | VESC ID | SERVO | Mission Planner |
| --- | --- | --- | --- |
| Лівий | 2 | SERVO2 ThrottleLeft | Test Motor C |
| Правий | 1 | SERVO3 ThrottleRight | Test Motor D |

Ліміти пізніше: ≤5 %, ≤1 s. VESC config не змінювати.

## 7. ТОЧНИЙ ТЕКСТ ДОПУСКУ (лише необхідні live зміни + один RELEASE)

**СТОП.** Чекаю цей текст. Motor Test у цьому допуску **немає**.

```
ДОПУСК DAY43 — STOP RESET + SERVICE OWNER + PARAM_SET UGVB + ОДИН RELEASE
boot 3a16863c-1c07-436b-8b0e-2325415dd751

Підтверджую передумови:
- платформа зафіксована
- ведучі колеса вивішені
- незалежний фізичний STOP готовий
- тяга ізольована: HOLD/DISARMED, без Motor Test, без ARM; ненавмисний запуск двигунів недопустимий

Допускаю live СТРОГО в цьому порядку і лише це:
1) STOP RESET штатним Owner (зняти STOP latch). Без обходу захистів.
2) Live enable service Owner:
   прибрати --brake-hold-only;
   увімкнути --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL
   з --functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751;
   sole serial зберегти; другий serial owner заборонити.
3) PARAM_SET лише UGVB_APPLY_ONLY=0 і UGVB_SERVICE для WEB MANUAL (типово 3).
   Інших PARAM_SET не допускаю. VESC config не змінювати.
4) Один короткий RELEASE штатним WEB service path.
5) Після RELEASE — зупинитись і запитати моє фізичне підтвердження
   відпускання ЛІВОГО і ПРАВОГО гальма.

ЗАБОРОНЕНО цим допуском:
- Motor Test
- ARM
- моторні команди / командний шлях тяги
- продовження до Motor Test без нового допуску

Підпис оператора / дата / час:
```

## 8. Підтвердження цього кроку підготовки

**Не виконувались:** STOP RESET, live зміна Owner profile, PARAM_SET, RELEASE, Motor Test, ARM, моторні команди, рух, зміна VESC config, другий serial owner.
