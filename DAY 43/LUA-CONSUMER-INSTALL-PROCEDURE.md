# DAY43 — підготовка install/rollback інтегрованого ugv_brake.lua

Цей документ готує пізніший допущений live install.
Зараз live install не виконується. Pixhawk не змінюється.
ARM, RELEASE, STOP RESET, рух, PARAM_SET і моторні команди заборонені.

LIVE MOTION: BLOCKED.
Live install зараз NOT RUN.
FC live backup NOT RUN.

## Один autoload

Прийнятий inventory: у `/APM/scripts` рівно один autoload `.lua` — `ugv_brake.lua`.
Другий autoload заборонений.
`ugv_auto_traction.lua` не ставиться поруч.

Кандидат:
`DAY 43/lua_consumer/ugv_brake.lua`

Оригінал для rollback:
`DAY 43/lua_consumer/backup/ugv_brake.lua`
SHA256 `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`

Це той самий живий cutoff Lua, який уже стоїть як єдиний autoload.

## Backup без зупинки Owner

Зроблено в цьому кроці:
- репозиторна копія оригіналу `DAY 43/lua_consumer/backup/ugv_brake.lua`
- Pi attested copy `/var/lib/ugv-day43-lua-consumer/backup/ugv_brake.lua.attested`
- джерело Pi copy: `/var/lib/ugv-day30-4e59f5a/candidate.lua`
- hash обох `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`

Owner не зупинявся. Exclusive serial не відкривався. `/dev/ttyACM0` не відкривався.

Свіжий download `/APM/scripts/ugv_brake.lua` з FC потребує exclusive `/dev/ttyACM1` і зупинки Owner.
Цей live FC backup зараз NOT RUN. Захисти не обходились.

Наявний installer під час пізнішого допущеного install сам зберігає поточний FC файл у backup перед swap.

### Обов’язковий preflight Lua 5.3

З чистого checkout до передавання файлів або зупинки Owner запустити:

```sh
sh 'DAY 43/lua_consumer/preflight-lua53.sh'
```

За потреби вказати шлях до перевіреного компілятора через LUAC53. Скрипт перевіряє фактичний банер Lua 5.3.x, sealed SHA256 та виконує перевірку синтаксису без створення байткоду. Lua 5.1 і штатний luac без підтвердженої версії не дають допуску.

**LIVE INSTALL — BLOCKED через контракт Rover 4.7.2.** Виклик set_steering_and_throttle існує у Lua API, але Rover повертає false поза Guided/Auto-Guided. У кандидата гілка ненульової тяги допускає тільки MANUAL, а pcall не перевіряє boolean результат. Нульовий виклик також відхиляється в HOLD. Окрема наявна дія STOP запитує HOLD і DISARM та залишає гальма в APPLY. Відхилений виклик нуля не є доказом відсікання тяги. До виправлення й повторної незалежної перевірки цього контракту живу заміну Lua не виконувати. Наявні gate-и й процедури нижче залишаються умовами майбутнього окремого допуску.

Джерела: [Lua binding Rover 4.7.2](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/AP_Scripting/generator/description/bindings.desc), [реалізація Rover 4.7.2](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/Rover/Rover.cpp).

## Install path

Наявний installer:
`DAY 30/web-direct-lua-install.py`
SHA256 `ed3ff3856ec9dc43167d8e278c0d910e225aca49da852f79986e049c962bcdc5`

Він пише лише `/APM/scripts/ugv_brake.lua`.
Він не робить PARAM_SET. Він лише читає `UGVB_APPLY_ONLY=1` і `UGVB_SERVICE=0`.
Якщо ці значення вже такі, заміна Lua можлива без PARAM_SET.
`DAY 30/install-web-release-15s.sh` робить PARAM_SET і зараз не використовується.

Пізніший допущений install:
1. Окремий операторський допуск.
2. Свіжий read-only зріз: HOLD/DISARMED, STOP, inhibit, APPLY 999/999, TX OFF.
3. `sudo -n true`.
4. Фізичне підтвердження.
5. PARAM_SET не виконується, якщо APPLY-only уже стоїть.
6. Зупинити Owner лише на exclusive serial window.
7. Installer зберігає поточний `/APM/scripts/ugv_brake.lua`, пише лише новий `ugv_brake.lua`, читає назад, Lua restart.
8. Перевірити єдиний autoload, HOLD/DISARMED, APPLY 999/999, тяга вимкнена.
9. Повернути Owner HOLD-only. Один serial owner.

Не ставити другий autoload `.lua` в `/APM/scripts`.
Не змінювати Maximum Duty Cycle.
PARAM_SET не виконується.

## Rollback

Rollback повертає оригінал SHA256 `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`.

Джерела rollback:
- `DAY 43/lua_consumer/backup/ugv_brake.lua`
- `/var/lib/ugv-day43-lua-consumer/backup/ugv_brake.lua.attested`
- installer backup, який з’явиться лише під час пізнішого допущеного swap

Rollback також потребує exclusive serial і зупинки Owner.
Зараз rollback live NOT RUN.

## Тяга після пізнішого install

Навіть після заміни Lua тяга лишається вимкненою:
HOLD/DISARMED, STOP cutoff, APPLY 999/999, `UGVB_APPLY_ONLY=1`, `BRAKE_HOLD_ONLY`.
Команда duty clamp ±0.02 не є гарантією фактичного VESC duty при Maximum Duty Cycle 0.95 і Current Control.

## Що ще треба допустити

Окремий операторський допуск на live встановлення інтегрованого `ugv_brake.lua` з вимкненою тягою.
Поки цього допуску немає, live install лишається закритим.
