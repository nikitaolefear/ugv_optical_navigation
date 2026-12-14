# DAY43 — Стендовий Motor Test через Mission Planner

Статус: **підготовка до допуску**. Live кроки **не виконувались**.

- RELEASE — не виконувався
- Motor Test / моторні команди — не виконувались
- ARM — не виконувався
- STOP RESET — не виконувався
- PARAM_SET — не виконувався
- Конфігурація VESC не змінювалась (`Maximum Duty Cycle=0.95` лишається)
- GUIDED / автономна місія / оптична навігація / нова HMI-архітектура — не потрібні

Пріоритет: штатне відпускання механічних гальм у режимі обслуговування + підготовка до контрольованого Mission Planner Motor Test.

## 0. Підтвердження оператора (зафіксовано)

Оператор підтвердив перед цією підготовкою:

| № | Підтвердження | Статус |
| --- | --- | --- |
| 1 | Працездатність **програмного STOP** під час Motor Test | **підтверджено оператором** |
| 2 | **Фізичний аварійний STOP** перевірений | **підтверджено оператором** |
| 3 | Ровер **зафіксований**, ведучі колеса **вивішені** | **підтверджено оператором** |

Ці факти є операторськими підтвердженнями. Агент їх не відтворював і не повторював фізичних перевірок STOP.

## 1. Короткий зріз захистів (read-only)

Без аудитів. Live команд не було.

| Поле | Значення |
| --- | --- |
| Boot | `3a16863c-1c07-436b-8b0e-2325415dd751` |
| Owner | sole `/dev/ttyACM1`, PID `137684` |
| Режим | HOLD / custom_mode `4`, **DISARMED** |
| STOP latch | `true`, `reset_available=false` |
| GPIO17 contact | `RELEASED` (FRONT) |
| Гальма | APPLY `999/999` FRESH, `brake_release=HOLD` |
| Owner argv | `--brake-hold-only` **є**; `--isolated-brake-cycle` **немає**; `--externalnav-observe-only`; `--first-motion-traction` |
| Traction readiness | `ready=false`, reason `BRAKE_HOLD_ONLY` |
| WEB brake | `release_blocker=BRAKE_SERVICE_REQUIRED` |
| Persist cutoff | `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0` |
| Lua | свіжий `UGVB_HOLD_RX APPLY_ONLY` |
| RTData | FRESH L ID=2 / R ID=1; RPM≈0; fault=0 |
| `movement_allowed` | `false` |

Фізичний STOP ріже живлення всього ровера. Програмний STOP: GPIO17 → Pi → Owner → brake APPLY; живлення не ріже.

## 2. Адресація Motor Test

| Сторона | VESC ID | ESC Index | Слот | SERVO | Function | Mission Planner |
| --- | --- | --- | --- | --- | --- | --- |
| Лівий | 2 | 1 | 1 | SERVO2 | ThrottleLeft | **Test Motor C** |
| Правий | 1 | 2 | 2 | SERVO3 | ThrottleRight | **Test Motor D** |

Ліміти проби: throttle **≤5 %**, duration **≤1 s**, одна сторона за раз. VESC config не змінювати.

## 3. Практична підготовка штатного service RELEASE

Мета: увімкнути наявний maintenance/service шлях відпускання гальм **без** обходу захистів і **без** live виконання зараз.

### 3.1 Що зняти / увімкнути (порядок після допуску)

| Крок | Дія | Навіщо | Зараз |
| --- | --- | --- | --- |
| A | **STOP RESET** штатним Owner | зняти `stop_latch`; інакше WEB RELEASE → `BRAKE_STOP_RESET_REQUIRED` | **не виконано** — у допуску |
| B | Прибрати **`--brake-hold-only`** з Owner | зняти `BRAKE_HOLD_ONLY` | live ще HOLD-only |
| C | Додати **`--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`** (+ актуальний `--functional-brake-boot-id`) | штатний WEB MANUAL service; зняти `BRAKE_SERVICE_REQUIRED` | offline candidate готовий |
| D | FC: `UGVB_APPLY_ONLY=0` і `UGVB_SERVICE` для WEB/service | Lua зараз `APPLY_ONLY`; без цього RELEASE не відкриється | лише **PARAM_SET за допуском** |
| E | Відновити свіжий **`UGVSTOPC1`** / зняти cutoff latch штатно після STOP RESET | поки cutoff latched — RELEASE **не** знімає APPLY | залежить від A |
| F | Тримати **APPLY**, доки не буде окремого допуску на RELEASE | безпечний старт | APPLY зараз |
| G | Один штатний **RELEASE** (WEB HMI) | відпустити механічні гальма для Motor Test | **не виконано** |

Offline candidate (не застосований live):  
`DAY 43/drive_setup/candidate/bench_motor_test_owner_notes.md`  
`DAY 43/drive_setup/candidate/ugv-hmi.bench-service.conf.candidate`

### 3.2 Що саме ще блокує RELEASE зараз

1. `--brake-hold-only` → `BRAKE_HOLD_ONLY`
2. немає `--isolated-brake-cycle` → `BRAKE_SERVICE_REQUIRED`
3. `stop_latch=true` / `reset_available=false` → потрібен **STOP RESET**
4. Lua `APPLY_ONLY` → потрібен service/`UGVB_APPLY_ONLY=0` (PARAM_SET лише з допуском)
5. Cutoff `UGVSTOPC1` latched → RELEASE не знімає APPLY, доки cutoff активний

### 3.3 Наявні механізми (без нової архітектури)

- WEB brake APPLY/RELEASE: `DAY 41/PHYSICAL-BRAKE-OPERATOR-CARD.md`
- Owner isolated WEB MANUAL: `DAY 31/integration/owner-launch.patch` (`VESC_ISOLATED_WEB_MANUAL`)
- `ugv_brake.lua`: APPLY/RELEASE + cutoff; cutoff переважає RELEASE
- Mission Planner Motor Test — штатний ArduPilot шлях
- RTData: `http://127.0.0.1:8082/api/telemetry` → `vesc_rtdata`

## 4. Послідовність проби (лише після повного допуску)

0. APPLY підтверджено (PWM + фізично).
1. STOP RESET → service Owner (B+C) → PARAM_SET APPLY_ONLY/SERVICE якщо треба (D).
2. Один **RELEASE** → оператор **фізично** підтверджує відпускання L і R (колеса вивішені, ровер зафіксований).
3. Motor Test **C = LEFT** ≤5 % / ≤1 s → stop → RPM≈0.
4. Motor Test **D = RIGHT** ≤5 % / ≤1 s → stop → RPM≈0.
5. Негайний **APPLY** → HOLD/DISARMED → sole serial збережений.

Якщо Motor Test вимагає ARM — лише в межах допуску; після проби DISARM. Зараз ARM не робити.

Телеметрія під час проби: RTData `duty`/`rpm`/`motor_current_a`/`fault_code`. PWM ≠ duty VESC.

## 5. Чекліст перед запуском (оператор підтверджує наступним допуском)

Перед будь-яким live кроком оператор має явно підтвердити:

- [ ] Фізичне відпускання гальм буде перевірене **після** RELEASE (окремо L і R); колеса вивішені; ровер зафіксований
- [ ] Допустима команда Motor Test: **C=LEFT**, потім **D=RIGHT**; throttle **≤5 %**; duration **≤1 s** кожен
- [ ] Контроль зупинки готовий: **програмний STOP** (підтверджена працездатність під час Motor Test) + **фізичний аварійний STOP**
- [ ] Умови **нормального** завершення зрозумілі: RPM≈0, fault=0, APPLY 999/999, HOLD/DISARMED, sole serial, RELEASE неактивний
- [ ] Умови **аварійного** завершення зрозумілі: фіз./програмний STOP; `|duty|>0.02`; fault≠0; рух рами; не той привід; втрата RTData/sole serial
- [ ] Порядок live: STOP RESET → service Owner → (PARAM_SET якщо треба) → RELEASE → Motor Test C → Motor Test D → APPLY
- [ ] Не допускаються: зміна VESC config, другий serial owner, обхід STOP latch

## 6. Умови завершення

### Аварійне

Негайно фізичний і/або програмний STOP. Не продовжувати без нового допуску.

- фізичний STOP
- програмний STOP / STOP latch
- `|duty| > 0.02`
- `fault_code ≠ 0`
- неочікуваний рух рами / зрив фіксації
- крутиться не той привід
- втрата RTData FRESH або sole serial
- Motor Test не зупиняється

### Нормальне

- обидва тести зупинені; RPM≈0; fault=0; |duty|≈0
- APPLY 999/999, фізично затиснуто L і R
- HOLD/DISARMED; sole serial; RELEASE неактивний
- записані літера MP, %, тривалість, max |duty|/струм/RPM по сторонах

## 7. ТОЧНИЙ ТЕКСТ ОПЕРАТОРСЬКОГО ДОПУСКУ (наступний крок)

**СТОП.** Агент чекає цей текст. Без нього live кроки не стартують.

```
ДОПУСК DAY43 СТЕНДОВИЙ MOTOR TEST / SERVICE RELEASE
boot 3a16863c-1c07-436b-8b0e-2325415dd751

Уже підтверджено мною раніше:
- програмний STOP працездатний під час Motor Test
- фізичний аварійний STOP перевірений
- ровер зафіксований, ведучі колеса вивішені

Перед запуском підтверджую чекліст:
- після RELEASE перевірю фізичне відпускання L і R
- Motor Test: C=LEFT потім D=RIGHT, ≤5% throttle, ≤1s кожен
- контроль зупинки: програмний STOP + фізичний STOP готові
- умови нормального і аварійного завершення прийняті

Допускаю live СТРОГО в цьому порядку:
1) STOP RESET штатним Owner (зняти STOP latch). Без обходу захистів.
2) Live enable service Owner для цього boot:
   прибрати --brake-hold-only;
   додати --isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL
   з --functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751;
   sole serial зберегти; другий serial owner заборонити.
3) PARAM_SET лише якщо потрібно для service:
   UGVB_APPLY_ONLY=0 і/або UGVB_SERVICE для WEB MANUAL.
   Інших PARAM_SET не допускаю. VESC config не змінювати.
4) Один короткий RELEASE штатним WEB service path.
   Після RELEASE — моє фізичне підтвердження відпускання L і R.
5) Якщо Mission Planner Motor Test вимагає ARM — один ARM лише для тесту,
   одразу після проби DISARM.
6) Motor Test LEFT = Test Motor C (SERVO2 / VESC ID=2), ≤5%, ≤1s; stop.
7) Motor Test RIGHT = Test Motor D (SERVO3 / VESC ID=1), ≤5%, ≤1s; stop.
8) Негайний APPLY 999/999 і HOLD/DISARMED.

Аварія → фізичний STOP і/або програмний STOP; |duty|>0.02; fault≠0;
рух рами; не той привід; втрата RTData/sole serial. Без нового допуску не продовжувати.

Підпис оператора / дата / час:
```

## 8. Підтвердження підготовки

У цій підготовці **не виконувались**: RELEASE, Motor Test, моторні команди, ARM, PARAM_SET, STOP RESET, рух платформи, зміна VESC config, live enable service Owner, створення другого serial owner.
