# DAY43 — Стендовий Motor Test через Mission Planner

Статус поточного кроку: **BLOCKED — немає штатного каналу RELEASE/Motor Test**.  
Live STOP RESET / Owner profile / PARAM_SET / RELEASE / Motor Test / ARM — **не виконувались**.  
Live Owner **не** перемикався (щоб не лишити напівувімкнений service без робочого RELEASE).

Гілка: `feature/ugv-day43-vesc-commissioning`.

Пріоритет: штатний стендовий Motor Test **із живленням VESC** (колеса вивішені).

## BLOCKER — продовження після sudo зупинене

`sudo -n true` = **OK** (оператор авторизував sudo). NEED_SUDO_V знято.

Короткий зріз (boot `3a16863c-1c07-436b-8b0e-2325415dd751`): HOLD/DISARMED; Owner sole `/dev/ttyACM1`; `--brake-hold-only`; APPLY; `BRAKE_SERVICE_REQUIRED`.

Перевірка штатного path (без обходу):

| Крок | Результат |
| --- | --- |
| sudo для service Owner | доступний |
| Candidate WEB MANUAL у `/var/lib/ugv-day30-4e59f5a` | код є (`VESC_ISOLATED_WEB_MANUAL`) |
| HTTPS nginx `ugv-hmi.conf` | **немає** `POST /api/pixhawk/brakes/release` і `apply` (лише GET status) |
| HMI `127.0.0.1:8083` brakes | потрібен вхід (401); сесії оператора в агента немає |
| MAVLink для Motor Test | Owner sole ACM1; **немає** UDP/TCP mavlink; Owner/HMI API **немає** `DO_MOTOR_TEST` |
| Другий serial (`/dev/ttyACM0` вільний) | **заборонено** інструкцією |

**Конкретний технічний блокер:** штатний канал для `RELEASE` + `Motor Test` недоступний — nginx не проксує POST brakes release/apply, а для Mission Planner Motor Test немає MAVLink endpoint без другого serial owner.

Обхід (відкрити ACM0, правити nginx, імпровізувати API) **не** виконувався.  
STOP RESET / live service Owner / PARAM_SET / RELEASE / Motor Test **не** стартували.

## 0. Підтвердження оператора (передумови)

| № | Підтвердження | Статус |
| --- | --- | --- |
| 1 | Програмний STOP перевірений | підтверджено оператором |
| 2 | Фізичний STOP перевірений | підтверджено оператором |
| 3 | Ровер зафіксований, колеса вивішені, оператор поза зоною | підтверджено оператором |
| 4 | Motor Test із живленням VESC у стендовому service | допущено завданням |
| 5 | sudo | **OK** (`sudo -n true`) |
| 6 | Штатний RELEASE + Motor Test transport | **BLOCKED** (nginx POST brakes + немає MAVLink без 2nd serial) |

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
