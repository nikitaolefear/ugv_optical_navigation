# DAY43 — Стендовий Motor Test через Mission Planner

Статус: **підготовка**. Процедура складена. Live **не виконувалась**.

- RELEASE — не виконувався
- Motor Test / моторні команди — не виконувались
- ARM — не виконувався
- STOP RESET — не виконувався
- PARAM_SET — не виконувався
- Конфігурація VESC не змінювалась (`Maximum Duty Cycle=0.95` лишається)
- GUIDED / автономна місія / оптична навігація / нова HMI-архітектура — не потрібні

Пріоритет: практичний стендовий прогін кожного приводу окремо через штатний **Mission Planner → Motor Test**, після контрольованого RELEASE механічних гальм наявним service path.

## 1. Короткий зріз захистів (read-only, цей boot)

Знято з Pi без команд руху / RELEASE / ARM / PARAM_SET / STOP RESET.

| Поле | Значення |
| --- | --- |
| Boot | `3a16863c-1c07-436b-8b0e-2325415dd751` |
| Owner | sole `/dev/ttyACM1`, PID `137684` |
| Режим | HOLD / custom_mode `4`, **DISARMED** |
| STOP latch | `true`, `reset_available=false` |
| Inhibit | файл `/run/ugv-disarm-policy/inhibit` присутній |
| Гальма | APPLY `999/999` FRESH, `brake_release=HOLD` |
| Owner argv | є `--brake-hold-only`, є `--externalnav-observe-only`, є `--first-motion-traction`, немає `--isolated-brake-cycle` |
| Traction readiness | `ready=false`, reason `BRAKE_HOLD_ONLY` |
| WEB brake | `release_blocker=BRAKE_SERVICE_REQUIRED` |
| Persist cutoff | `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0`, wire `UGVSTOPC1` |
| Lua status | свіжий `UGVB_HOLD_RX APPLY_ONLY` |
| RTData | FRESH: лівий ID=2 duty≈0 RPM=0 fault=0; правий ID=1 duty≈0 RPM=0 fault=0 |
| `movement_allowed` | `false` |
| Blocking | `BRAKE_HOLD_ONLY`, `NATIVE_ELRS_INTERLOCK_UNVERIFIED`, `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED`, `TRUSTED_STATIONARY_HOLD_EVIDENCE_UNAVAILABLE` |

Фізичний STOP ріже живлення всього ровера. Програмний STOP: GPIO17 → Pi → Owner → brake APPLY; живлення не ріже.

## 2. Наявні штатні механізми (без нової архітектури)

Використати вже описані шляхи:

| Механізм | Де | Призначення для стенду |
| --- | --- | --- |
| Drive acceptance / cutoff | `DAY 42/DRIVE-ACCEPTANCE-PROCEDURE.md` | порядок захистів до будь-якого руху |
| VESC power-on | `DAY 42/VESC-POWER-ON-PROCEDURE.md` | живлення без команди моторів |
| WEB brake APPLY/RELEASE | `DAY 41/PHYSICAL-BRAKE-OPERATOR-CARD.md`, `DAY 40/PHYSICAL-BRAKE-ACCEPTANCE-ADMISSION.md` | штатний RELEASE після service profile |
| `ugv_brake.lua` | APPLY/RELEASE, CH8, WEB-direct; cutoff `UGVSTOPC1` | поки cutoff latched — RELEASE не знімає APPLY |
| Owner service | `--isolated-brake-cycle` / WEB MANUAL; зараз блокує `--brake-hold-only` | вихід з HOLD-only у service |
| Mission Planner Motor Test | штатний ArduPilot ESC/мотор тест | коротка проба LEFT, потім RIGHT |
| RTData | Owner `http://127.0.0.1:8082/api/telemetry` → `vesc_rtdata` | фактичні duty/RPM/струми/fault |

Інтегрований traction consumer на FC **не** вимагається для цієї проби. Старий live `ugv_brake.lua` достатній для гальм/cutoff.

## 3. Адресація приводів для Motor Test

Підтверджена карта (без моторних команд; RTData цього boot):

| Сторона | VESC ID | UAVCAN ESC Index | Pixhawk слот | SERVO | Function | Mission Planner |
| --- | --- | --- | --- | --- | --- | --- |
| Лівий | 2 | 1 | 1 | **SERVO2** | ThrottleLeft | **Test Motor C** |
| Правий | 1 | 2 | 2 | **SERVO3** | ThrottleRight | **Test Motor D** |

Правило Rover skid-steer: для `ThrottleLeft`/`ThrottleRight` у Mission Planner Motor Test літера **C = лівий**, **D = правий**.

Обов’язкова перевірка під час допущеної проби: RTData має показати відгук саме тієї сторони. Якщо крутиться не той привід — негайно STOP і не продовжувати.

## 4. Що саме блокує RELEASE і Motor Test зараз

### RELEASE блокують (усі активні):

1. **`--brake-hold-only`** → `BRAKE_HOLD_ONLY` / `traction_readiness.ready=false`
2. **`BRAKE_SERVICE_REQUIRED`** → Owner не в isolated/WEB service path (`--isolated-brake-cycle` відсутній)
3. **STOP latch** (`stop_latch=true`, `reset_available=false`) → штатний WEB RELEASE повертає `BRAKE_STOP_RESET_REQUIRED` після зняття HOLD-only
4. **Lua APPLY_ONLY** (`UGVB_HOLD_RX APPLY_ONLY`) → профіль APPLY-only; RELEASE не відкривається, поки `UGVB_APPLY_ONLY≠0`
5. **Cutoff `UGVSTOPC1`** → у `ugv_brake.lua` поки cutoff latched, RELEASE **не** знімає APPLY

### Motor Test додатково:

- Механічні гальма в **APPLY** — колеса затиснуті; стендова проба потребує короткого **RELEASE**
- Якщо Mission Planner / Rover вимагає **ARM** для Motor Test — це **окремий** пункт допуску (зараз ARM не робити)
- Якщо для виходу з APPLY_ONLY / увімкнення service потрібен **PARAM_SET** (`UGVB_APPLY_ONLY`, `UGVB_SERVICE`) — це **окремий** пункт допуску (зараз PARAM_SET не робити)
- Зміна VESC config **заборонена**

**Висновок:** перед будь-яким RELEASE потрібен окремий допуск на **STOP RESET** (і на вихід з HOLD-only / service path). Зараз STOP RESET / RELEASE / Motor Test / ARM / PARAM_SET **не виконувати**.

## 5. Передумови стенду (оператор)

Перед допуском оператор підтверджує фізично:

- ровер **зафіксований**, ведучі колеса **вивішені** (не торкаються землі)
- обидва механізми гальм видно з безпечної позиції
- фізичний аварійний STOP перевірений і досяжний
- руки поза зоною коліс і приводів
- оператор присутній біля машини
- SA/SB/SC/SD у відомому безпечному положенні (за замовчуванням вгору)
- стіки в нейтралі
- зона вільна; ніхто не стоїть у площині можливого руху рами

## 6. Вхід у штатний maintenance / service path (після допусків)

Порядок **лише після** окремого операторського допуску на кожен крок. Агент зараз ці кроки **не виконує**.

1. Read-only зріз: boot, HOLD/DISARMED, sole serial, APPLY 999/999, RTData FRESH, STOP latch.
2. **STOP RESET** (окремий допуск) — зняти програмний STOP latch штатним Owner RESET; не обходити latch.
3. Вимкнути профіль **BRAKE_HOLD_ONLY** і увійти в наявний service path:
   - штатний Owner isolated/WEB MANUAL (`--isolated-brake-cycle …`) **або** еквівалентний уже погоджений service selector;
   - якщо потрібен FC `UGVB_SERVICE` / `UGVB_APPLY_ONLY=0` через PARAM_SET — лише за окремим рядком допуску.
4. Підтвердити: cutoff/`UGVSTOPC1` дозволяє штатний RELEASE (не latched cutoff, що тримає APPLY).
5. Тримати **APPLY**, доки не буде окремого допуску на RELEASE.
6. Mission Planner підключити **read-only / як GCS** без другого serial owner на Pi: не відкривати `/dev/ttyACM1` другим процесом; типово UDP/TCP до FC через наявний міст або окремий порт FC, який не відбирає Owner sole serial. Якщо єдиний шлях — USB ACM і він у Owner — **не** створювати другого serial owner; використати наявний MAVLink endpoint Owner/Pi.

Offline-кандидат argv (не застосовувати live без допуску): див. `DAY 43/drive_setup/candidate/bench_motor_test_owner_notes.md`.

## 7. Точна послідовність стендової проби (після всіх допусків)

Консервативні ліміти проби (без зміни VESC):

| Параметр | Ліміт |
| --- | --- |
| Сторона | лише одна за раз |
| Throttle Motor Test | старт **3 %**, максимум **5 %** |
| Тривалість | **≤ 1.0 s** на сторону (краще 0.5–1.0 s) |
| Повтор | не більше **одного** короткого повтору на сторону після повної зупинки |
| Пауза між LEFT і RIGHT | ≥ 3 s, мотори зупинені, RPM≈0 |
| VESC Maximum Duty Cycle | **0.95 без змін** |

### Кроки

0. **APPLY** підтверджено (PWM 999/999 і фізично затиснуто). RTData: RPM≈0, |duty|≈0, fault=0.
1. Окремий допуск на **RELEASE** отримано.
2. Один штатний **RELEASE** (WEB-direct HMI або погоджений CH8 service — той шлях, який відкритий допуском). Підтвердити фізичне відпускання L і R.
3. Mission Planner → Motor Test:
   - **LEFT:** Test Motor **C**, throttle ≤5 %, duration ≤1 s.
   - Зупинити тест. Переконатись: RPM≈0, струми≈0, рама не рухається.
4. **RIGHT:** Test Motor **D**, throttle ≤5 %, duration ≤1 s.
   - Зупинити тест. RPM≈0.
5. Негайно штатний **APPLY** (обидва боки). Підтвердити фізичне затискання.
6. Повернути безпечний профіль: HOLD/DISARMED, гальма APPLY, за потреби знову HOLD-only — лише за погодженою процедурою повернення.
7. Не лишати RELEASE активним після проби.

Під час кроків 3–4 читати телеметрію:

- Owner: `curl -s http://127.0.0.1:8082/api/telemetry` → `vesc_rtdata.left|right` (`duty`, `rpm`, `motor_current_a`, `battery_current_a`, `fault_code`, `state`)
- Mission Planner: ESC/Status / Messages за наявністю; PWM **не** вважати duty VESC

## 8. Умови АВАРІЙНОГО завершення

Негайно: **фізичний STOP** і/або програмний STOP (APPLY через Owner) + не продовжувати без нового допуску.

Аварія, якщо будь-що з переліку:

- спрацював **фізичний STOP**
- спрацював **програмний STOP** / STOP latch
- **|duty| > 0.02** на будь-якому VESC (RTData)
- **fault_code ≠ 0**
- неочікуваний **рух рами** / зрив фіксації
- крутиться **не той** привід
- **втрата телеметрії** RTData (не FRESH) під час проби
- втрата sole serial Owner / з’явився другий serial owner
- Motor Test «залип» / не зупиняється після Stop
- будь-який сумнів у контролі

Після аварії: мотори без команди, APPLY якщо можливо без ризику, фізичний STOP якщо контроль втрачено, зафіксувати boot/час/причину. **STOP RESET для продовження проби не використовувати** без нового окремого допуску.

## 9. Умови НОРМАЛЬНОГО завершення

Усі пункти мають бути істинні:

- обидва Motor Test зупинені оператором
- мотори зупинені: **RPM ≈ 0** на left і right
- RTData FRESH, **fault_code = 0**, |duty| ≈ 0 (спокій після проби)
- гальма **APPLY 999/999**, фізично затиснуті L і R
- **HOLD / DISARMED**
- Owner **sole** serial (`/dev/ttyACM1`), другого owner немає
- `movement_allowed=false` або еквівалентний безпечний стан після повернення профілю
- RELEASE не активний
- запис: яка літера MP (C/D), % throttle, тривалість, max |duty|/струм/RPM по кожній стороні

## 10. Що явно не входить у цю пробу

- GUIDED, AUTO, місії, оптична навігація
- перший лінійний проїзд / ELRS throttle run
- зміна VESC config / Maximum Duty Cycle
- новий control stack / другий serial owner
- live enable без тексту допуску нижче

## 11. Точний текст операторського допуску (наступний крок)

Скопіювати й підписати оператором. Агент **не** стартує жодного з пунктів без цього тексту.

```
ДОПУСК DAY43 СТЕНДОВИЙ MOTOR TEST — boot 3a16863c-1c07-436b-8b0e-2325415dd751

Підтверджую фізично зараз:
- ровер зафіксований, ведучі колеса вивішені
- фізичний аварійний STOP перевірений і досяжний
- оператор присутній, руки поза зоною коліс
- SA/SB/SC/SD безпечні, стіки в нейтралі

Допускаю СТРОГО в цьому порядку, окремо на кожен підкрок якщо позначено:
1) STOP RESET штатним Owner path (зняти STOP latch). Без обходу захистів.
2) Вихід з BRAKE_HOLD_ONLY у наявний service/WEB MANUAL path
   (isolated-brake-cycle або еквівалент). Live enable Owner argv — лише за цим допуском.
3) PARAM_SET лише якщо необхідно для service:
   UGVB_APPLY_ONLY=0 і/або UGVB_SERVICE для WEB-direct/service.
   Інших PARAM_SET не допускаю. VESC config не змінювати.
4) Один короткий RELEASE механічних гальм штатним WEB/CH8 service path.
5) Якщо Mission Planner Motor Test на Rover вимагає ARM — допускаю один ARM
   лише для Motor Test, одразу після проби — DISARM.
6) Motor Test LEFT = Mission Planner Test Motor C (SERVO2 / ThrottleLeft / VESC ID=2),
   throttle ≤5 %, duration ≤1 s; потім stop.
7) Motor Test RIGHT = Mission Planner Test Motor D (SERVO3 / ThrottleRight / VESC ID=1),
   throttle ≤5 %, duration ≤1 s; потім stop.
8) Негайний APPLY 999/999 і повернення HOLD/DISARMED.

Аварійне завершення: фізичний STOP; програмний STOP; |duty|>0.02; fault≠0;
неочікуваний рух рами; не той привід; втрата RTData/sole serial.

Не допускаю: зміну VESC Maximum Duty Cycle; другий serial owner; обхід STOP latch;
GUIDED/місію; продовження після аварії без нового допуску.

Підпис оператора / дата / час:
```

## 12. Підтвердження цього коміту підготовки

У рамках підготовки **не виконувались**: RELEASE, Motor Test, моторні команди, ARM, PARAM_SET, STOP RESET, рух платформи, зміна VESC config, створення другого serial owner.
