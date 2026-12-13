# DAY42 — підготовлена процедура live install STOP cutoff

Цей документ лише готує пізніший допущений install.
Зараз live install не виконується. Живий Pi, Pixhawk, Owner і служби не змінюються.
ARM, RELEASE, STOP RESET, рух, PARAM_SET, Lua restart і фізичний STOP зараз заборонені.

LIVE MOTION: BLOCKED.
Перший ручний прогін не допущений.

## Один механізм, без другого autoload Lua

Прийнятий inventory: у `/APM/scripts` рівно один autoload `.lua` — `ugv_brake.lua`.

STOP cutoff входить через цей єдиний файл:

- кандидат: `DAY 42/stop_traction_cutoff/ugv_brake.lua`
- база кандидата: поточний живий Lua `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf`
- `DAY 42/stop_traction_cutoff/ugv_stop_cutoff.lua` лишається довідковим контрактом і **не** ставиться як другий autoload

Кандидат зберігає володіння гальмами SERVO 94/95.
На STOP він ставить HOLD mode 4 і DISARM.
Він не викликає ARM і не робить RELEASE.
Немає permit-значення: відсутній або застарілий `UGVSTOPC1` = CUTOFF.
Поки cutoff latched, гальма лишаються APPLY 999/999.

Наявний install path для заміни цього одного файлу:
`DAY 30/web-direct-lua-install.py`.
Він пише лише `/APM/scripts/ugv_brake.lua`.

## Owner TX

Живий запуск:
`ugv-hmi.service` → `/usr/local/libexec/ugv/start_hold_only.py` → `stop_latch_test.hold_runner`.

`start_hold_only.py` не вмикає `live_tx`. Кандидат launcher лишається без цього прапорця:
`DAY 42/owner_candidate/start_hold_only.py`
SHA256 бази: `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7`.

Виклик `OwnerStopCutoff` має бути в `hold_runner.owner_tick`, одразу після `brake.tick(fd)` і до `production.tick()`.
Кандидат:
`DAY 42/owner_candidate/hold_runner.py`
База живого файлу: `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`.

Модулі для пізнішого копіювання в
`/var/lib/ugv-day30-4e59f5a/payload/production_stop/`:

- `cutoff.py`
- `wire.py`
- `owner_cutoff.py`
- `owner_hook.py`

Живий payload не містить `linear_controller.py`.
`cutoff.py` використовує локальну константу `DUTY_LIMIT = 0.02` і не імпортує DAY 34 `linear_controller`.
`OwnerCutoffHook` має імпортуватись як `production_stop.owner_hook` без цього модуля.
Це той самий один cutoff, не другий механізм.

`OwnerCutoffHook` створюється з `live_tx=False`.
Репозиторний default: `live_tx=false`.
Увімкнути TX можна лише пізніше через `enable_live_tx()`, і лише якщо одночасно є:

- окремий допуск install
- окремий допуск live TX
- маркери `/run/ugv-day42-stop-cutoff/install-admitted` і `/run/ugv-day42-stop-cutoff/live-tx-admitted`

Без цих допусків TX не пише в serial. Cutoff лишається fail-closed: Lua без свіжого `UGVSTOPC1` все одно HOLD+DISARM.

Duty limit лишається ±0.02. Steering 0. Лише вперед/назад. Auto-resume немає.

## PARAM_SET

`DAY 30/web-direct-lua-install.py` **не** робить PARAM_SET.
Він лише читає `UGVB_APPLY_ONLY=1` і `UGVB_SERVICE=0`. Якщо значення вже такі, заміна Lua можлива без PARAM_SET.

`DAY 30/install-web-release-15s.sh` викликає `force_apply_only` і робить PARAM_SET `UGVB_APPLY_ONLY` / `UGVB_SERVICE`. Цей script не використовувати без окремого допуску PARAM_SET.

Якщо на момент пізнішого install параметри вже APPLY-only, окремий PARAM_SET не потрібен.
Якщо ні — потрібен окремий допуск PARAM_SET. Зараз PARAM_SET не виконується.

## Lua restart і Owner restart

Заміна Lua через наявний installer зупиняє Owner, відкриває exclusive serial, пише `/APM/scripts/ugv_brake.lua`, читає назад, потім шле `MAV_CMD_SCRIPTING` STOP_AND_RESTART.

Перед Lua restart PWM гальм має бути 999/999 APPLY.
Під час restart останній PWM лишається на виході. Якщо останній PWM не 999/999, restart блокується.
Після restart знову підтвердити 999/999, HOLD/DISARMED, STOP latch, inhibit.

Owner restart: зупинити `ugv-hmi.service`, очистити `/run/ugv-pixhawk-control/backend.sock`, запустити HOLD-only Owner.
Під час зупинки Owner Lua APPLY-only тримає останній APPLY PWM.
Після старту: один serial owner, HOLD/DISARMED, STOP latch, inhibit, APPLY, ExternalNav TX OFF.

Порядок пізнішого допущеного install:

1. Свіжий read-only зріз: той самий boot або новий допуск, HOLD/DISARMED, STOP latched, inhibit, APPLY, TX OFF.
2. `sudo -n true`. Якщо пароль — оператор виконує `sudo -v`.
3. Фізичне підтвердження: ровер зафіксований, гальма затиснуті, C/D ізольовані, фізичний STOP досяжний, оператор присутній.
4. Якщо `UGVB_APPLY_ONLY`/`UGVB_SERVICE` ще не APPLY-only — окремий PARAM_SET допуск. Інакше PARAM_SET не робити.
5. Скопіювати Owner candidate з `live_tx=false`. Restart Owner. TX ще вимкнений.
6. Замінити лише `ugv_brake.lua` наявним `web-direct-lua-install.py`. Lua restart. PWM 999/999.
7. Перевірити HOLD/DISARMED, STOP, inhibit, APPLY, TX OFF, traction PWM 1500, Lua присутня як єдиний autoload.
8. Окремий допуск live TX. Лише тоді `enable_live_tx()`. Restart Owner. Підтвердити `UGVSTOPC1` і що HOLD/DISARMED/APPLY збережені.

Не ставити `ugv_stop_cutoff.lua` поруч.
Не змінювати Pixhawk params без окремого PARAM_SET допуску.
Не ARM, не RELEASE, не STOP RESET, не рухати.

## Що ще треба допустити перед live install

- live install admitted
- Owner update admitted
- Lua swap admitted
- Lua restart admitted
- Owner restart admitted
- live TX admitted, окремо від install
- PARAM_SET APPLY-only admitted, лише якщо параметри ще не APPLY-only
- фізичні підтвердження: C/D, фіксація, гальма, фізичний STOP, оператор
- свіжий HOLD/DISARMED і STOP latch
- `sudo -n` або операторський `sudo -v`

Поки цих допусків немає, live install лишається закритим.

Офлайн імпорт Owner candidate виправлено: `cutoff.py` більше не вимагає `linear_controller`.
Live install після цього виправлення не виконувався.
Підтвердження, що фізичний STOP досяжний, ще чекає оператора. Фізичний STOP не натискати.
