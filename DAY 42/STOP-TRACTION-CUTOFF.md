# DAY42 — STOP traction-cutoff

Дата: 13.12.2026.
Гілка: `feature/ugv-day42-stop-traction-cutoff`.
Базовий SHA: `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8`.
Backup: `backup/ugv-day42-20261213-midday`.
Поточний GitHub SHA: `ea800847041682abc46ff608aecd1bec385f0acf`.

Ізольована DISARMED-перевірка записана. Компонент production cutoff не прийнятий.
ARM, RELEASE, STOP RESET, рух, PARAM_SET, live install і safety bypass не виконувались.
Живлення після фізичного аварійного STOP не відновлювалось.
Приватні Windows-докази в Git не входять.

## Два різні механізми STOP

1. **Фізичний аварійний STOP** — апаратне зняття електричного живлення ровера.
   Після натискання очікувано зникають SSH, Pixhawk, Owner і телеметрія.
   Це не програмна відмова і не подія GPIO17.
2. **Програмний STOP** — шлях GPIO17 → Pi → Owner → brake APPLY і STOP latch.
   Цей шлях не знімає живлення ровера і не є апаратним power-cutoff.

Дубль апаратного power-cutoff не розроблявся.
Програмний STOP latch уже був активний до фізичного натискання.
Фізичний аварійний STOP — окрема апаратна подія.

## Стан обладнання

Boot ізольованої перевірки: `bfaeb733-d222-49eb-8db1-85b0321cc8cd`.

Останній живий зріз до фізичного аварійного STOP, 16:10:16 UTC:

| Перевірка | Результат |
| --- | --- |
| SSH | PASS, `ugvs2@192.168.110.60` |
| Owner | PID 17701, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false`, GPIO17 FRONT=`RELEASED` |
| Inhibit | YES |
| Movement | `movement_allowed=false` |
| Brake PWM | 999/999 APPLY |
| ExternalNav TX | OFF, sent 0 |
| ELRS | present/enabled/health=true |
| Канали | CH1=1500, CH2=1500, CH3=1496, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| Interlock | `physical_drive_interlocked=false`, `native_elrs_interlock=UNVERIFIED` |

SA/SB/SC/SD вгору. Лівий стік уже повернутий близько до нейтралі після reverse. Правий стік у нейтралі.

Після команди оператор натиснув фізичний аварійний STOP.
Одна коротка перевірка о 16:12:14 UTC: ping timeout, SSH timeout, Owner/телеметрія недоступні.
Записано `EXPECTED_POWER_CUT`.
Повторних reconnect, exclusive window, Owner restore і power restore не було.

Поки Pi без живлення, програмно неможливо далі читати HOLD, latch, PWM і telemetry.
Фізичне утримання гальм після зняття живлення зараз може підтвердити лише оператор/апаратура, не Owner.

## Параметри Pixhawk на цьому boot, поки живлення було

Owner cache: `INITIAL_MODE=4`, `FS_ACTION=2`, `MODE_CH=6`.
`MODE1`, `MODE6`, `MOT_THR_MAX` у cache не було.
Окремий PARAM_VALUE readback у exclusive window не відкривався.
`MOT_THR_MAX=5` не є лімітом duty VESC ±0.02.

## Конфлікт native ELRS MANUAL і project STOP

Rover 4.7.2 `ModeManual::update()` передає газ лівого стіка в `g2.motors.set_throttle()`.
Поки DISARMED, `set_throttle()` ігнорує газ, а `output()` примусово ставить throttle 0.
Після ARM native MANUAL застосовує газ. Brake Lua керує лише SERVO5/6.

Програмний STOP: GPIO17 → Pi → Owner → brake APPLY.
APPLY гальма не є відсіканням команд тяги на обидва VESC.
Фізичний аварійний STOP знімає живлення ровера. Це інший захист.

Live cutoff через HOLD+DISARM на Pixhawk не встановлювався.

## Реалізовані зміни

Офлайн-пакет, live install не виконувався:

- `DAY 42/stop_traction_cutoff/cutoff.py` — fail-closed рішення для обох VESC
- `DAY 42/stop_traction_cutoff/wire.py` — Owner `NAMED_VALUE_INT` `UGVSTOPC1`
- `DAY 42/stop_traction_cutoff/owner_cutoff.py` — Owner tick, `live_tx=false`
- `DAY 42/stop_traction_cutoff/ugv_stop_cutoff.lua` — HOLD + DISARM, без ARM/RELEASE
- `DAY 42/stop_traction_cutoff/isolated_check.py` — підготовка ізольованої перевірки
- `DAY 42/test_stop_traction_cutoff.py` — 12/12 PASS

Live Owner не змінювався. Lua на Pixhawk не встановлювалась. `--first-motion-traction` не вмикався.

## Ізольована перевірка

Допуск: без ARM, RELEASE, STOP RESET і руху. Тяга C/D ізольована.
Спостереження PWM тяги: короткі exclusive windows `SERVO_OUTPUT_RAW`, Owner stop/restore.

| Фаза | Результат |
| --- | --- |
| A baseline | HOLD/DISARMED, програмний STOP latch, APPLY, TX OFF. Exclusive window тоді не відкривався: `sudo -n` вимагав пароль |
| B rest | Owner 964 → 12316. `SERVO_OUTPUT_RAW` servo1/3/4=1500, servo5/6=999. HEARTBEAT DISARMED HOLD |
| C лівий стік уперед | CH3=2011. servo1/3/4 лишились 1500. Owner 12316 → 14692 |
| D лівий стік назад | CH3=988. servo1/3/4 лишились 1500. Owner 14692 → 17701 |
| E нейтраль і фізичний STOP | CH3=1496 до натискання. Далі фізичний аварійний STOP. `EXPECTED_POWER_CUT` |

Поки DISARMED, відхилення лівого стіка не змінювало traction PWM 1500/1500/1500.
Це спостереження PWM команди, не вимір duty VESC.
Це не доказ live production cutoff після майбутнього ARM.

Програмний no-auto-resume після фізичного power cut зараз не продовжувався: Pi недоступний.
Автоматичний рух після повернення живлення заборонений. Це треба перевірити лише після окремого допуску на відновлення живлення.

Гальма мають фізично тримати ровер після зняття живлення.
PWM 999/999 APPLY до power cut не є фізичним доказом затиску після знеструмлення.

## Стан аварійного відсікання тяги

| Шар | Стан |
| --- | --- |
| Фізичний аварійний STOP / power cut | виконано оператором; живлення зараз зняте |
| Програмний STOP latch / Owner APPLY | був активний до power cut |
| HOLD / DISARMED | був активний до power cut |
| DISARMED stick observation | PWM тяги лишався 1500 |
| Lua cutoff на Pixhawk | не встановлено |
| Owner `UGVSTOPC1` live TX | вимкнено |
| Фізичне утримання гальм після power loss | потрібне окреме підтвердження оператора |
| Немає автоматичного руху після повернення живлення | NOT RUN, чекає окремого допуску на power restore |
| Прийняття production cutoff | не прийнято |

## Залишкові блокери

- Live install cutoff Lua / Owner TX: не допущений, не виконаний.
- Production traction live install: не виконаний.
- `native_elrs_interlock=UNVERIFIED`.
- `physical_drive_interlocked=false`.
- PWM не є виміром duty VESC.
- Фізичне утримання гальм після зняття живлення ще не записане як окреме підтвердження в цій задачі.
- No-auto-resume після повернення живлення не перевірявся: power restore не допускався.
- `MODE1` / `MODE6` / `MOT_THR_MAX` на цьому boot без PARAM_VALUE readback.
- Ровер зараз без живлення. Будь-яке відновлення живлення потребує окремого підтвердження оператора.

## Наступний практичний крок

Не відновлювати живлення зараз.
Не power-cycle.
Не просити оператора вмикати ровер у цій задачі.

Чекати окремого підтвердження оператора перед будь-яким power restore.
Після такого допуску спочатку короткий read-only startup: новий boot, HOLD/DISARMED, програмний STOP latch, inhibit, APPLY, TX OFF.
Окремо підтвердити, що гальма фізично тримали ровер без живлення і що після повернення живлення немає автоматичного руху.

LIVE MOTION: BLOCKED.
ARM, RELEASE, STOP RESET і рух цим завданням не дозволені.
