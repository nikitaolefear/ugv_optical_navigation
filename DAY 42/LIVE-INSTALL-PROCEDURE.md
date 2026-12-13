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
Конструктор і далі відмовляє `live_tx=True`.
Репозиторний default: `live_tx=false`.
Це той самий `OwnerCutoffHook`, не другий TX механізм.

Точний Owner call site у `DAY 42/owner_candidate/hold_runner.py`:

1. Після створення `OwnerCutoffHook(..., live_tx=False)` Owner startup викликає `maybe_enable_live_tx(stop_cutoff)`.
2. У `hold_runner.owner_tick`, перед `stop_cutoff.tick(fd)`, Owner знову викликає `maybe_enable_live_tx(stop_cutoff)`.
3. `maybe_enable_live_tx()` викликає `OwnerCutoffHook.enable_live_tx(install_admitted=True, live_tx_admitted=True)` лише якщо одночасно існують обидва файли-маркери:
   - `/run/ugv-day42-stop-cutoff/install-admitted`
   - `/run/ugv-day42-stop-cutoff/live-tx-admitted`
4. Якщо хоча б одного маркера немає, `enable_live_tx()` не викликається, `live_tx` лишається false, `UGVSTOPC1` у serial не пишеться.
5. `start_hold_only.py` як і раніше не вмикає `live_tx`.

Правило маркерів і persist:
- `/run/ugv-day42-stop-cutoff/install-admitted` і `live-tx-admitted` — лише поточний boot-допуск live TX
- `/run` не є постійним доказом install/readiness і не переживає reboot
- постійний fail-closed запис: `/var/lib/ugv-day42-stop-cutoff/install-record` і `readiness`
- після reboot валідний persist лишає cutoff встановленим і може відновити лише cutoff TX `UGVSTOPC1`
- persist ніколи не вмикає рух і не знімає блок тяги
- без persist і без `/run` маркерів Owner лишається `live_tx=false`; Lua без свіжого `UGVSTOPC1` все одно CUTOFF
- деталі пізнішого live deploy: `DAY 42/PERSIST-CUTOFF-PROCEDURE.md`

Після маркерів і Owner restart cutoff TX — це `UGVSTOPC1` `NAMED_VALUE_INT`, sys 255, comp 190, msgid 252, value 1.
Це не ExternalNav TX. ExternalNav TX має лишатись OFF, sent 0.

Підтвердження `UGVSTOPC1` після пізнішого допущеного enable:
- Owner єдиний serial owner
- HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999
- ExternalNav TX OFF
- на serial видно свіжий `UGVSTOPC1` від Owner 255/190
- `live_tx=true` лише для STOP cutoff
- немає автоматичного ARM/RELEASE/RESET/руху

Без цих допусків TX не пише в serial. Cutoff лишається fail-closed: Lua без свіжого `UGVSTOPC1` все одно HOLD+DISARM.
Відсутня або застаріла evidence лишається CUTOFF навіть після `live_tx=true`.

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
8. Окремий допуск live TX. Спочатку поставити оновлений Owner candidate з call site `maybe_enable_live_tx()`. Створити обидва маркери `/run/ugv-day42-stop-cutoff/install-admitted` і `/run/ugv-day42-stop-cutoff/live-tx-admitted`. Restart Owner. Owner startup/tick викликає `enable_live_tx()`. Підтвердити `UGVSTOPC1`, HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999 і ExternalNav TX OFF. Lua для цього кроку не змінювати, якщо єдиний `ugv_brake.lua` уже містить cutoff. PWM гальм під час Owner restart має лишатись 999/999 APPLY.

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
- оновлений Owner candidate з call site `maybe_enable_live_tx()` допущений до копіювання
- маркери `/run/ugv-day42-stop-cutoff/install-admitted` і `/run/ugv-day42-stop-cutoff/live-tx-admitted`
- PARAM_SET APPLY-only admitted, лише якщо параметри ще не APPLY-only
- фізичні підтвердження: C/D, фіксація, гальма, фізичний STOP, оператор
- свіжий HOLD/DISARMED і STOP latch
- `sudo -n` або операторський `sudo -v`

Поки цих допусків немає, live install лишається закритим.

Офлайн імпорт Owner candidate виправлено: `cutoff.py` більше не вимагає `linear_controller`.
Live install після цього виправлення виконано з `live_tx=false`.
Офлайн підготовлено Owner call site `maybe_enable_live_tx()`. Живий Owner цим документом не оновлюється.
Live TX на ровері зараз не вмикається. Фізичний STOP не натискати.
Офлайн persist реалізовано. Живий запис `/var/lib/ugv-day42-stop-cutoff/` цим документом не виконується.
