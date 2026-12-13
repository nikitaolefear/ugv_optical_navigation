# DAY42 — процедура persistent STOP cutoff

Live persist на попередньому boot виконано за окремим допуском.
Оператор виконав reboot. Новий boot `b1efeac9-4748-4679-8426-54d46ab4f252`.
Persist записи збереглись. `/run` маркери відсутні і не є persist proof.
`UGVSTOPC1` після reboot не підтверджено: `sudo -n` вимагає пароль. Live TX не вмикався.
Агент reboot не робив.

LIVE MOTION: BLOCKED.
ARM, RELEASE, STOP RESET, рух, PARAM_SET заборонені.

## Навіщо

`/run/ugv-day42-stop-cutoff/` не переживає reboot.
Ці маркери лишаються лише поточним boot-допуском live TX.
Вони не є постійним доказом install/readiness.

Постійний fail-closed запис:

- `/var/lib/ugv-day42-stop-cutoff/install-record`
- `/var/lib/ugv-day42-stop-cutoff/readiness`

Після reboot валідний запис лишає cutoff встановленим і дозволяє лише cutoff TX `UGVSTOPC1`.
Тяга лишається заблокованою. Рух не вмикається автоматично.
Пошкоджений або відсутній запис = fail-closed: live TX не відновлюється з persist, Lua без свіжого `UGVSTOPC1` все одно CUTOFF.

## Що вже є в репозиторії

- `DAY 42/stop_traction_cutoff/persist.py`
- `DAY 42/owner_candidate/production_stop/persist.py`
- `maybe_enable_live_tx()` спочатку читає persist, потім `/run` маркери
- persist ніколи не ставить `motion_admitted=true`

## Пізніший допущений live порядок

Потрібен окремий допуск оператора. Старі boot-допуски не є дозволом на нову конфігурацію.

1. Короткий read-only зріз: той самий очікуваний boot або новий допуск, HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999, ExternalNav TX OFF.
2. `sudo -n true`. Якщо пароль — оператор виконує `sudo -v`.
3. Фізично: ровер зафіксований, гальма затиснуті, C/D ізольовані, фізичний STOP досяжний, оператор присутній. Фізичний STOP не натискати.
4. Скопіювати оновлений Owner candidate: `hold_runner.py`, `production_stop/owner_hook.py`, `persist.py`, `cutoff.py`, `owner_cutoff.py`, `wire.py`. Lua не змінювати, якщо єдиний `ugv_brake.lua` уже містить cutoff.
5. Створити каталог `/var/lib/ugv-day42-stop-cutoff/` і записати обидва persist-файли з тілом із `persist.py`. Це запис install cutoff, не допуск руху.
6. `/run` маркери можна лишити лише як поточний boot-допуск. Після reboot вони зникнуть і не є persist proof.
7. Owner restart HOLD-only. PWM гальм має лишатись 999/999 APPLY.
8. Підтвердити: один serial owner, HOLD/DISARMED, STOP latch, inhibit, APPLY, `UGVSTOPC1`, `live_tx=true` лише для cutoff, `movement_allowed=false`, немає ARM/RELEASE/RESET/руху.
9. Reboot persistence check — лише після окремого допуску reboot. Reboot виконує оператор. Після reboot cutoff має лишитись встановленим, тяга заблокованою, рух закритим до пізнішого допуску. Якщо `sudo -n` для serial observe `UGVSTOPC1` вимагає пароль, оператор виконує `sudo -v`. Live TX не вмикати без нового допуску.

Не ставити другий autoload Lua.
Не вмикати `--first-motion-traction`.
Не робити PARAM_SET без окремого допуску.
