# DAY43 — Стендовий Motor Test через Mission Planner

Статус: **інфраструктура Owner/nginx увімкнена; фізичний оберт коліс НЕ отримано**.  
Гілка: `feature/ugv-day43-vesc-commissioning`. Boot `3a16863c-1c07-436b-8b0e-2325415dd751`.

## Результат live виконання (Owner path)

### Що змінено

| Компонент | Зміна |
| --- | --- |
| nginx `ugv-hmi.conf` | додано POST `/api/pixhawk/brakes/release\|apply\|keep` (auth HMI) |
| Owner `server.py` | loopback POST `/api/bench/*` дозволено |
| Owner `bench_motor_test.py` | обмежений `DO_MOTOR_TEST` + UGVB `PARAM_SET` через sole FD `/dev/ttyACM1` |
| Owner `hold_runner.py` | wire bench tick + `/api/bench/motor-test\|param-set\|brakes/*` |
| service drop-in | тимчасово `VESC_ISOLATED_WEB_MANUAL`+HOLD-only; **після циклу знято**, повернено HOLD-only |

Кандидати в репо: `DAY 43/drive_setup/candidate/bench_motor_test.py`, `live_hold_runner.py`, `live_server.py`, `live_ugv-hmi.conf`, `zzzzz-day43-bench-service.conf`.

### Цикл

1. sudo OK → service Owner WEB MANUAL увімкнено  
2. PARAM_SET `UGVB_SERVICE=3`, `UGVB_APPLY_ONLY=0` — **надіслано** (Owner FD, ok)  
3. APPLY / RELEASE API — **REQUESTED** (з KEEP lease)  
4. Motor Test C (instance 3, 5%, 1s) — **команда надіслана** sole FD  
5. Зупинка RPM≈0 підтверджена перед D  
6. Motor Test D (instance 4, 5%, 1s) — **команда надіслана**  
7. APPLY → повернено HOLD-only drop-in  

### Телеметрія під час C/D

| Проба | peak \|duty\| L/R | peak \|RPM\| L/R | peak \|I\| | fault | stop |
| --- | --- | --- | --- | --- | --- |
| C | ≈0.0005 / 0.0005 | **0 / 0** | 0 | 0 | yes |
| D | ≈0.0006 / 0.0002 | **0 / 0** | 0 | 0 | yes |

VESC voltage лишалась ~64 V. **Оберту коліс не було.**

### Фактичний блокер фізичного ефекту

Під час «RELEASE» servo гальм лишився **PWM 999/999 APPLY**.  
Причина: WEB MANUAL вимагає `stop_latch=true`, а live `ugv_brake.lua` при latched cutoff **не знімає APPLY** навіть на RELEASE.  
Тому механічні гальма не відпустились; `DO_MOTOR_TEST` пішов у FD, але RTData RPM лишився 0.

ARM не виконувався.

### Фінальний захищений стан (після restore)

| Поле | Значення |
| --- | --- |
| Owner | sole `/dev/ttyACM1`, HOLD-only |
| Режим | HOLD / **DISARMED** |
| STOP latch | `true` |
| Гальма | APPLY 999/999 |
| `movement_allowed` | `false` |
| WEB | `BRAKE_SERVICE_REQUIRED` |
| nginx POST brakes | **залишено** увімкненим |
| bench API код | **залишено** в Owner package (disabled без isolated) |

Другий serial не відкривався. VESC config не змінювалась. Довільний MAVLink/CAN TX не відкривався.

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
