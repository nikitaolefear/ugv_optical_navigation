# DAY43 — Постійний штатний SERVICE MODE

Гілка: `feature/ugv-day43-vesc-commissioning`.  
Архітектура: чинні Owner + Lua + WEB (без нової платформи).

## Призначення

Багаторазовий сервісний режим для стенду:

1. Вхід / вихід зі SERVICE MODE  
2. Гальма APPLY / RELEASE  
3. Motor Test C (лівий) і D (правий) окремо  
4. Команда до **15%**, тривалість до **5 с**  
5. Телеметрія обох VESC  
6. Зупинка тесту  
7. Аварійний STOP з безумовним пріоритетом  

SERVICE MODE **не** є постійним дозволом ненавмисної тяги.

## Ліміти

| Параметр | Значення |
| --- | --- |
| Throttle command max | **15%** |
| Duration max | **5 s** (завжди обмежена в часі) |
| Abort за фактичним VESC \|duty\| | **±0.02 (±2%)** — не обходити |
| Автоповтор тяги | **заборонений** |

## Timed traction permit vs STOP cutoff

| Сигнал | Роль |
| --- | --- |
| `UGVSTOPC1` | Аварійний STOP cutoff (Owner TX). У Lua `stop_seen` → `clear_mt_permit` + `request_cutoff` + `hold_throttle` + APPLY. |
| `UGVSRVMT01` | Короткий permit вікна Motor Test (value = remaining ms, 1…5000; ім’я рівно 10 байт). Поки вікно свіже і гальма RELEASE — Lua **не** б’є `hold_throttle`, щоб `DO_MOTOR_TEST` міг дійти до VESC. |
| Owner session | Під час MT Owner **тимчасово не шле** `UGVSTOPC1` (cutoff код лишається); після кінця вікна / STOP — TX cutoff знову. |

Пріоритет: **STOP / GPIO / emergency > MT permit > idle hold**.

## Enter / exit без PARAM_SET і без рестарту Owner

Після **одного** live install (Lua SERVICE=3 + Owner з SERVICE MODE API + WEB MANUAL drop-in):

| Дія | API | PARAM_SET? | Owner restart? |
| --- | --- | --- | --- |
| Enter | `POST /api/service/enter` | ні | ні |
| Exit | `POST /api/service/exit` (робить APPLY) | ні | ні |
| Status | `GET /api/service/status` | — | — |
| Telemetry | `GET /api/service/telemetry` | — | — |
| Brakes | `POST /api/bench/brakes/apply\|release\|keep` | ні (release/keep лише після enter) | ні |
| Motor Test | `POST /api/bench/motor-test` `{motor, throttle_pct, duration_s}` | ні | ні |
| Stop test | `POST /api/service/stop` | ні | ні |
| Emergency | `POST /api/service/stop` `{"emergency": true}` | ні | ні |

Разовий PARAM_SET `UGVB_SERVICE=3`, `UGVB_APPLY_ONLY=0` — лише при першому install / якщо FC втратив param після повного wipe. Enter/exit **не** вимагають PARAM_SET.

Після **reboot Pi/Owner**: `service_mode=false` (protected). Після **reboot FC**: Lua знову fail-closed; SERVICE=3 param зазвичай лишається на FC.

## Файли

| Файл | Зміст |
| --- | --- |
| `DAY 43/lua_consumer/ugv_brake_service3.lua` | `UGVSRVMT01` + STOP priority |
| `DAY 43/drive_setup/candidate/service_mode.py` | Session enter/exit/MT window |
| `DAY 43/drive_setup/candidate/bench_motor_test.py` | 15%/5s, duty abort 0.02 |
| `DAY 43/drive_setup/candidate/live_hold_runner.py` | API + cutoff suppress під MT |
| `DAY 43/test_service_mode.py` | Offline тести |
| `DAY 43/drive_setup/candidate/install_service_mode_live.py` | Live deliver з backup |

## Готовність до фізичного приймання

Чеклист API/захистів (без оберту коліс, поки оператор не підтвердить фізичну готовність):

- [x] Enter → `service_mode=true`, bench enabled  
- [x] Exit → APPLY, `service_mode=false`  
- [x] Release/keep заблоковані без enter (403 `SERVICE_MODE_INACTIVE`)  
- [x] Motor Test без enter → `SERVICE_MODE_INACTIVE`  
- [x] Stop/emergency знімає MT window / виходить із service і повертає cutoff TX  
- [x] Restart Owner → SERVICE MODE inactive (session flag у пам’яті процесу)  
- [x] Ліміти 15%/5s відхиляють більші значення (`THROTTLE_LIMIT` / `DURATION_LIMIT`)  
- [x] Live deliver на Pi з backup Lua (`/var/lib/ugv-day43-service-mode/`)  

**Потребує окремого операторського допуску:** фізичний Motor Test з очікуваним обертом колеса (платформа зафіксована, колеса вивішені, фізичний STOP готовий).

## ЕТАП A — фізичне приймання (RELEASE)

| Крок | Статус |
| --- | --- |
| Enter SERVICE MODE | OK |
| Motor Test | **НЕ виконувався** |
| Телеметрійний RELEASE | **OK** — PWM L/R **2000/2000**, `brake_command=RELEASE`, `UGVB_REL_RX WEB_MANUAL` |
| KEEP lease | **Owner auto-KEEP** (і helper) тримає RELEASE поки SERVICE MODE активний |
| Фізичне підтвердження L/R | **підтверджено оператором** (відпущені і залишаються) |
| ЕТАП B Motor Test C/D | виконано на 5%/1s; **фізичного оберту не зафіксовано**; APPLY+exit → захищений стан (див. `SERVICE-MODE-STAGE-B.md`) |

### Чому гальма були фізично затиснуті (PWM 999)

1. **Корінь (раніше):** incomplete MAVFTP `cmd_put` без `process_ftp_reply("CreateFile")` — `/APM/scripts/ugv_brake.lua` на FC зник.
2. **Повторний затиск після короткого RELEASE:** зовнішній KEEP process помер (`KEEP_PROCESS_DEAD`) → Lua `permit_lease` (~2 s) протух → APPLY. Не cutoff «форсує APPLY», а відсутність KEEP.
3. **Стабілізація:** Owner `ServiceMode.tick_release_keep()` шле `BRAKE_WEB_KEEP` кожні ~100 ms після `RELEASE`, поки SERVICE MODE активний; `APPLY` / `exit` / GPIO emergency знімають keep і роблять APPLY. Аварійний STOP не відключений.
4. Lua: `UGVSTOPC1` не форсує механічний APPLY (лише MT revoke + hold_throttle).

## Заборони (дотримано)

- VESC config не змінювати  
- Duty ±0.02 abort збережено  
- Cutoff код не видаляти; лише timed suppress TX під MT  
- Другий serial не відкривати  
- Нову архітектуру не створювати  
