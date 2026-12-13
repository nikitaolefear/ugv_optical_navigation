# DAY42 — STOP traction-cutoff

Дата: 13.12.2026.
Гілка: `feature/ugv-day42-stop-traction-cutoff`.
Базовий SHA: `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8`.
Backup: `backup/ugv-day42-20261213-midday`.

Робота WIP. Компонент не прийнятий.
ARM, RELEASE, STOP RESET, рух, PARAM_SET, live install і safety bypass не виконувались.
Загальні аудити, карта пульта, прийняті ELRS-перевірки, 5MIN USB і 35MIN HOLD не повторювались.
Приватні Windows-докази в Git не входять.

## Стан обладнання після ввімкнення

Новий boot після обіднього вимкнення. Старі допуски не переносились.

Короткий read-only зріз о 15:56:33 UTC. Команд керування не було.

| Перевірка | Результат |
| --- | --- |
| SSH | PASS, `ugvs2@192.168.110.60`, BatchMode |
| Pi boot | `bfaeb733-d222-49eb-8db1-85b0321cc8cd` |
| Попередній boot до обіду | `a4172e74-6f6b-43ab-b707-b104b6d91696` |
| Owner | PID 964, `ugv-hmi.service` active/running, NRestarts 0 |
| Gateway | PID 966, active/running, NRestarts 0 |
| Auth | PID 1415, active/running, NRestarts 0 |
| FC | HOLD / DISARMED, heartbeat 0.769 s, firmware 4.7.2 |
| STOP | latched, `reset_available=false`, GPIO17 FRONT=`RELEASED` |
| Trusted inhibit | YES, `/run/ugv-disarm-policy/inhibit` |
| Movement | `movement_allowed=false` |
| Brake PWM | 999/999, `brake_command=APPLY`, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| ELRS | RC present/enabled=true, health=false, `rc_state=FRESH` |
| Канали | CH1=1500, CH2=1500, CH3=1504, CH4=1500, CH5=999, CH6=999, CH8=999 |
| Interlock | `physical_drive_interlocked=false`, `native_elrs_interlock=UNVERIFIED` |
| Serial owner | `fuser /dev/ttyACM1` без sudo: лише PID 964 |
| Recorder / exclusive | процесів recorder/exclusive не знайдено |

SA вгору, SB вгору, лівий стік і правий стік у нейтралі за телеметрією.
RC health=false на новому boot. Це поточний зріз, не повтор прийнятої ELRS-перевірки.
PWM 999/999 лишається командою APPLY, не фізичним доказом затиску.

Приватний файл: `C:\Users\user\Documents\UGV-Day42-secure-20261213\after-lunch\after-lunch-readonly-snapshot.txt`
SHA256 `da747b55b8812d057df353da8a544fc4126a68b07737b6babc35a276dcf9ca31`.

## Параметри Pixhawk

92-parameter readback не повторювався.
Exclusive targeted readback не відкривався: немає окремого допуску оператора на exclusive window.

Owner cache на цьому boot:

| Parameter | Owner cache | Вік |
| --- | --- | --- |
| `INITIAL_MODE` | 4 | ~373 s, зчитано на boot |
| `FS_ACTION` | 2 | ~372 s, зчитано на boot |
| `MODE_CH` | 6 | ~374 s, зчитано на boot |

`MODE1`, `MODE6`, `MODE2`, `MOT_THR_MIN`, `MOT_THR_MAX` Owner cache не показує.
Спостережений HOLD при SB вгору / CH6=999 узгоджується з дообіднім `MODE1=4`, але це не PARAM_VALUE readback.
`MOT_THR_MAX=5` не є підтвердженим лімітом duty VESC ±0.02.

## Конфлікт native ELRS MANUAL і project STOP

Rover 4.7.2 `ModeManual::update()` передає газ лівого стіка в `g2.motors.set_throttle()`.
Поки DISARMED, `set_throttle()` ігнорує газ, а `output()` примусово ставить throttle 0.
Після ARM native MANUAL застосовує газ. Brake Lua керує лише SERVO5/6 і цей тракт не перехоплює.

`vehicle:set_steering_and_throttle()` у Rover 4.7.2 працює лише в GUIDED. Цей виклик не перехоплює native MANUAL.

Поточний STOP: GPIO17 → Pi → Owner → brake APPLY.
APPLY гальма не є відсіканням команд тяги на обидва VESC.
`physical_drive_interlocked=false`. `native_elrs_interlock=UNVERIFIED`.

Існуючий first-motion Lua, який вимагає MANUAL і викликає steering/throttle API, цей конфлікт не закриває.

## Реалізовані зміни

Офлайн-пакет, live install не виконувався:

- `DAY 42/stop_traction_cutoff/cutoff.py` — fail-closed рішення для обох VESC
- `DAY 42/stop_traction_cutoff/wire.py` — Owner `NAMED_VALUE_INT` `UGVSTOPC1`
- `DAY 42/stop_traction_cutoff/owner_cutoff.py` — Owner tick, `live_tx=false`
- `DAY 42/stop_traction_cutoff/ugv_stop_cutoff.lua` — HOLD + DISARM, без ARM/RELEASE
- `DAY 42/stop_traction_cutoff/isolated_check.py` — підготовка ізольованої перевірки
- `DAY 42/test_stop_traction_cutoff.py` — 12/12 PASS

Практичне рішення на наявному обладнанні:

1. STOP latch лишається термінальним. Автоматичного відновлення тяги немає.
2. Cutoff вимагає HOLD і DISARM. HOLD обнуляє газ. DISARM блокує `set_throttle()` і вихід тяги.
3. Обидва VESC отримують duty 0. Поворот заборонений. Ліміт duty ±0.02.
4. Невідомий, застарілий або суперечливий доказ = CUTOFF.
5. Фізична ізоляція C/D лишається гарантованим апаратним відсіканням, доки live check не виконано.
6. `MOT_THR_MAX=5` не використовується як ліміт VESC ±0.02.

Live Owner не змінювався. Lua на Pixhawk не встановлювалась. `--first-motion-traction` не вмикався.

## Стан аварійного відсікання тяги

| Шар | Стан |
| --- | --- |
| STOP latch / Owner APPLY | активний на цьому boot |
| HOLD / DISARMED | активний на цьому boot |
| Native MANUAL intercept через HOLD+DISARM | реалізовано офлайн, live не встановлено |
| Lua cutoff на Pixhawk | не встановлено |
| Owner `UGVSTOPC1` live TX | вимкнено |
| Фізичне відсікання C/D | потрібне свіже підтвердження оператора |
| Незалежний STOP як traction-cutoff | NOT RUN |
| Прийняття компонента | WIP, не прийнято |

Поточний живий захист тяги: DISARMED, HOLD, STOP latch, inhibit, `movement_allowed=false`.
Це не доказ, що GPIO17 STOP відсікає команди тяги після майбутнього ARM.

## Підготовлена ізольована перевірка

Перевірка має йти лише з фізично ізольованими приводами C/D.
Owner diagnostics зараз показують PWM гальм 5/6 і не показують motor PWM.
Спостереження команд тяги потребує `SERVO_OUTPUT_RAW` в exclusive window.

Порядок після свіжого фізичного підтвердження і окремого допуску:

1. Лишати SA вгору, SB вгору, стіки в нейтралі, HOLD/DISARMED, STOP latched.
2. Підтвердити ізоляцію C/D, затиск обох гальм, досяжний незалежний STOP, присутність оператора.
3. Не виконувати ARM, RELEASE, STOP RESET і рух.
4. Спостерігати, що відхилення лівого стіка / CH3 не створює duty VESC.
5. Натиснути незалежний STOP і підтвердити latch, APPLY і нульові команди тяги.
6. Підтвердити відсутність автоматичного відновлення після STOP.

Без допуску перевірка лишається BLOCKED / NOT RUN.

## Залишкові блокери

- Незалежний STOP traction-cutoff live check: NOT RUN, WIP, BLOCKER.
- Live install cutoff Lua / Owner TX: не допущений, не виконаний.
- Production traction live install: не виконаний.
- `native_elrs_interlock=UNVERIFIED`.
- `physical_drive_interlocked=false`.
- `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED`.
- `BRAKE_POSITION_SENSOR_ABSENT`.
- RC health=false на новому boot.
- `MODE1` / `MODE6` / `MOT_THR_MAX` на цьому boot без PARAM_VALUE readback.
- Exclusive window і будь-яка live зміна конфігурації потребують окремого допуску.
- Свіже фізичне підтвердження після обіднього boot ще не отримане в цій задачі.

## Наступний практичний крок

Оператор підтверджує українською:

1. Ровер фізично нерухомий.
2. Обидва гальма затиснуті.
3. Тяга C/D ізольована.
4. Незалежний STOP досяжний.
5. Оператор присутній.

Після цього потрібен окремий допуск на перевірку STOP як відсікання команд тяги.
Якщо оператор не підтвердить умови або не дасть допуск, live check лишається BLOCKED.
Тяга C/D лишається ізольованою.

LIVE MOTION: BLOCKED.
ARM, RELEASE, STOP RESET і рух цим завданням не дозволені.
