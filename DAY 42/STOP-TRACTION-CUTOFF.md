# DAY42 — STOP traction-cutoff

Дата: 13.12.2026.
Гілка: `feature/ugv-day42-stop-traction-cutoff`.
Базовий SHA: `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8`.
Backup: `backup/ugv-day42-20261213-midday`.
Поточний GitHub SHA: `7ffcba7d31d6f8759a6400c2673a29d93a3467ab`.

Ізольована DISARMED-перевірка записана. Фізичний аварійний STOP прийнятий.
Компонент production cutoff не прийнятий і live не встановлений.
ARM, RELEASE, STOP RESET, рух, PARAM_SET, live install і safety bypass не виконувались.
Фізичний STOP повторно не натискався.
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

## Прийнятий фізичний STOP і гальма

Оператор натиснув фізичний аварійний STOP. Результат прийнятий. Повторного тесту power cut не було.

Підтвердження оператора після повного зняття живлення:

- обидва механічні гальма лишились фізично затиснутими
- ровер зафіксований
- тяга C/D ізольована
- оператору дозволено відновити електричне живлення стандартною операторською процедурою

Агент живлення не відновлював і power-cycle не робив.
Фізичне утримання гальм — спостереження оператора, не PWM і не програмний GPIO17/Owner STOP.

## Ізольована перевірка до power cut

Boot до знеструмлення: `bfaeb733-d222-49eb-8db1-85b0321cc8cd`.
Останній Owner до power cut: PID 17701.

| Фаза | Результат |
| --- | --- |
| A baseline | HOLD/DISARMED, програмний STOP latch, APPLY, TX OFF |
| B rest | `SERVO_OUTPUT_RAW` servo1/3/4=1500, servo5/6=999 |
| C лівий стік уперед | CH3=2011. servo1/3/4 лишились 1500 |
| D лівий стік назад | CH3=988. servo1/3/4 лишились 1500 |
| E нейтраль і фізичний STOP | CH3=1496. Далі фізичний аварійний STOP. `EXPECTED_POWER_CUT` |

Поки DISARMED, відхилення лівого стіка не змінювало traction PWM 1500/1500/1500.
Це спостереження PWM команди, не вимір duty VESC.
Це не доказ live production cutoff після майбутнього ARM.

## Startup після операторського відновлення живлення

Це новий boot. Старі допуски не переносились, крім поточної інструкції короткого захищеного startup.

Коротке вікно probe: SSH з’явився о 16:17:03 UTC після трьох timeout.
Перший зріз Owner: Pi UTC 16:07:34, uptime 22.88 s. Команд керування не було.

| Перевірка | Результат |
| --- | --- |
| SSH | PASS, `ugvs2@192.168.110.60` |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Попередній boot | `bfaeb733-d222-49eb-8db1-85b0321cc8cd` |
| Owner | PID 967, NRestarts 0, active/running, єдиний serial owner |
| Gateway | PID 969 |
| Auth | PID 1550 |
| FC | HOLD / DISARMED, firmware 4.7.2 |
| Програмний STOP | latched, `reset_available=false`, GPIO17 FRONT=`RELEASED` |
| Inhibit | YES |
| Movement | `movement_allowed=false` |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| ELRS | present/enabled/health=true, `rc_state=FRESH` |
| Канали | CH1=1500, CH2=1500, CH3=1496, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| Interlock | `physical_drive_interlocked=false`, `native_elrs_interlock=UNVERIFIED` |
| `sudo -n true` на першому startup | FAIL, password required |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Немає автоматичного ARM: `pixhawk_disarmed=true`.
Немає автоматичного RELEASE: `brake_release=HOLD`.
Немає автоматичного STOP RESET: `reset_available=false`.
Немає дозволу руху: `movement_allowed=false`.
ExternalNav TX лишився OFF.

На першому startup exclusive window `SERVO_OUTPUT_RAW` не відкривався: `sudo -n` вимагав пароль.

## Traction PWM на новому boot після `sudo -v`

Оператор підтвердив, що на boot `4e0a2473-5b51-4fec-9323-c2606cefbb1b` виконав `sudo -v` у своєму SSH.
Повторна перевірка агента: `sudo -n true` PASS. Обходу пароля не було.

Свіжий зріз перед exclusive window, Pi UTC 16:19:20, uptime 141.20 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 967, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Канали | CH1=1500, CH2=1500, CH3=1496, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Коротке exclusive window 16:19:30–16:19:35 UTC: Owner stop, `SERVO_OUTPUT_RAW` і HEARTBEAT, Owner restore одразу.
PARAM_SET, ARM, RELEASE, STOP RESET, рух і live install не виконувались.

`SERVO_OUTPUT_RAW` source 1/1:

| Канал | Значення |
| --- | --- |
| servo1 | 1500 |
| servo3 | 1500 |
| servo4 | 1500 |
| servo5 | 999 |
| servo6 | 999 |
| HEARTBEAT | DISARMED, HOLD, `base_mode=1` |

Traction PWM на новому boot — нейтральна DISARMED-команда 1500/1500/1500.
Гальма 999/999 APPLY.
Це PWM команди, не вимір duty VESC.

Owner відновлено: PID 967 → 4731. NRestarts 0. Після restore Owner знову єдиний serial owner `/dev/ttyACM1`.
Післявіконний зріз Pi UTC 16:19:39, той самий boot:

- HOLD / DISARMED
- програмний STOP latched, `reset_available=false`
- inhibit YES
- brake PWM 999/999 APPLY, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`
- SA/SB/SC/SD вгору, стіки близько нейтралі

Немає автоматичного відновлення команд тяги після power restore:
FC лишився DISARMED, traction PWM 1500/1500/1500, гальма APPLY, рух заборонений.

## Реалізовані зміни

Офлайн-пакет, live install не виконувався:

- `DAY 42/stop_traction_cutoff/cutoff.py` — fail-closed рішення для обох VESC
- `DAY 42/stop_traction_cutoff/wire.py` — Owner `NAMED_VALUE_INT` `UGVSTOPC1`
- `DAY 42/stop_traction_cutoff/owner_cutoff.py` — Owner tick, `live_tx=false`
- `DAY 42/stop_traction_cutoff/ugv_stop_cutoff.lua` — HOLD + DISARM, без ARM/RELEASE
- `DAY 42/stop_traction_cutoff/isolated_check.py` — підготовка ізольованої перевірки
- `DAY 42/test_stop_traction_cutoff.py` — 12/12 PASS

Live Owner не змінювався. Lua на Pixhawk не встановлювалась. `--first-motion-traction` не вмикався.

## Стан аварійного відсікання тяги

| Шар | Стан |
| --- | --- |
| Фізичний аварійний STOP / power cut | прийнято; повторно не тестувалось |
| Гальма після power loss | обидва механічні гальма лишились затиснутими, підтвердження оператора |
| Новий boot після power restore | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| HOLD / DISARMED | підтверджено на новому boot |
| Програмний STOP latch / inhibit / APPLY | підтверджено на новому boot |
| Автоматичне відновлення ARM/RELEASE/RESET/руху | не спостерігалось |
| Traction PWM на новому boot | 1500/1500/1500, DISARMED нейтраль; гальма 999/999 |
| Owner після exclusive window | відновлено, PID 4731, єдиний serial owner |
| Lua cutoff на Pixhawk | не встановлено |
| Owner `UGVSTOPC1` live TX | вимкнено |
| Прийняття production cutoff | не прийнято |

## Залишкові блокери

- Live install cutoff Lua / Owner TX: не допущений, не виконаний.
- Production traction live install: не виконаний.
- `native_elrs_interlock=UNVERIFIED`.
- `physical_drive_interlocked=false`.
- PWM не є виміром duty VESC.
- `MODE1` / `MODE6` / `MOT_THR_MAX` на новому boot без PARAM_VALUE readback.
- LIVE MOTION лишається BLOCKED.

## Наступний практичний крок

Live install у цьому прогоні не виконувався.
Traction PWM на новому boot уже підтверджено. Наступний крок — окремий допуск оператора на live install.

Готовий програмний компонент:

1. `DAY 42/stop_traction_cutoff/ugv_stop_cutoff.lua` — Pixhawk Lua: HOLD + DISARM, без ARM/RELEASE.
2. `DAY 42/stop_traction_cutoff/owner_cutoff.py` — Owner tick, зараз `live_tx=false`.
3. `DAY 42/stop_traction_cutoff/wire.py` — пакет `UGVSTOPC1`.
4. `DAY 42/stop_traction_cutoff/cutoff.py` — fail-closed рішення для обох VESC.

Перед live install ще потрібні:

- окремий допуск оператора на live install Lua і Owner TX
- свіже фізичне підтвердження на новому boot: ровер зафіксований, гальма затиснуті, C/D ізольовані, фізичний STOP досяжний, оператор присутній
- `sudo -v` в SSH оператора, якщо install потребує root

Лишається забороненим: ARM, RELEASE, STOP RESET, рух, PARAM_SET, safety bypass, повтор фізичного STOP, `--first-motion-traction`.

LIVE MOTION: BLOCKED.
