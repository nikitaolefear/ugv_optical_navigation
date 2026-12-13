# DAY42 — STOP traction-cutoff

Дата: 13.12.2026.
Гілка: `feature/ugv-day42-stop-traction-cutoff`.
Базовий SHA: `63ebc9fc38681d9d52bacb6fd51a5fef76907ae8`.
Backup: `backup/ugv-day42-20261213-midday`.
Поточний GitHub SHA: `5c5ed25b75c0bfb537a422fa4cda774df44c3418`.
База цього запуску: `324b576af4a178263cba7f35b621c8a8e45e8524`.

Ізольована DISARMED-перевірка записана. Фізичний аварійний STOP прийнятий.
Компонент production cutoff встановлений. Допущений live TX STOP cutoff увімкнено.
Офлайн реалізовано persist cutoff і інтеграцію production traction без увімкнення руху.
Допущений live persist STOP cutoff розгорнуто на попередньому boot.
Оператор виконав reboot. Read-only reboot persistence check виконано на новому boot `b1efeac9-4748-4679-8426-54d46ab4f252`.
Persist записи збереглись. `/run` маркери відсутні і не є persist proof.
Після операторського `sudo -v` `UGVSTOPC1` підтверджено: 41 кадр за 3 s. Live TX не вмикався. `/run` маркери не відтворювались.
ARM, RELEASE, STOP RESET, рух, PARAM_SET і safety bypass не виконувались.
Фізичний STOP повторно не натискався.
USB/HOLD аудити і TX map повторно не виконувались.
Оператор допустив подачу живлення VESC C/D. Агент живлення не подавав.
Після короткого вікна Pi не показав ознак живлення VESC на наявних інтерфейсах.
DISARMED stick checks у цьому запуску не повторювались.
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

## Live install після допуску оператора

Оператор допустив live install готового програмного компонента: Lua HOLD+DISARM і Owner TX.
Агент живлення не відновлював і не знімав.

Свіжий зріз перед рішенням про install, Pi UTC 16:21:37, uptime 278.52 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 4731, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.
HOLD/DISARMED і STOP latch були активні, тому перевірка процедури install могла продовжитись.

### Результат install: BLOCKED

Live install не виконаний. Новий live-шлях не вигадувався.
Файли Owner, Lua на Pixhawk і `ugv-hmi.service` не змінювались.
Owner PID лишився 4731.

Точні відсутні частини наявної процедури:

1. У `DAY 42/` немає процедури live install cutoff. Немає install-скрипта для `ugv_stop_cutoff.lua` і немає Owner update path для `UGVSTOPC1`.
2. Наявний Pixhawk Lua install path — `DAY 30/web-direct-lua-install.py`. Він замінює лише `/APM/scripts/ugv_brake.lua`. Окремого запису другого autoload-файлу `ugv_stop_cutoff.lua` цей шлях не робить.
3. Прийнятий Lua inventory вимагає в `/APM/scripts` рівно один autoload `.lua`: `ugv_brake.lua`. Зайвий autoload `.lua` = FAIL. Додати `ugv_stop_cutoff.lua` поруч означало б новий механізм, не наявну процедуру.
4. Наявний Owner/Lua install script `DAY 30/install-web-release-15s.sh` викликає `force_apply_only` і робить PARAM_SET `UGVB_APPLY_ONLY` / `UGVB_SERVICE`. Цей допуск PARAM_SET забороняє.
5. Живий Owner: `ugv-hmi.service` → `/usr/local/libexec/ugv/start_hold_only.py`, WorkingDirectory `/var/lib/ugv-day30-4e59f5a/payload/owner`. У цьому payload немає `UGVSTOPC1`, `OwnerStopCutoff`, `owner_cutoff` і `ugv_stop_cutoff`.
6. `DAY 42/stop_traction_cutoff/owner_cutoff.py` лишається офлайн-класом з `live_tx=false`. У встановленому Owner немає гачка, який увімкнув би цей TX без нової інтеграції в `hold_runner.py` / `start_hold_only.py`.

Тому Lua HOLD+DISARM на Pixhawk не встановлювалась.
Owner TX `UGVSTOPC1` не вмикався.
Exclusive window `SERVO_OUTPUT_RAW` у цьому вікні не відкривався: install не відбувся, попередній PWM 1500/1500/1500 і гальма 999/999 лишаються останнім допущеним readback цього boot.

Після BLOCKED зріз Pi UTC 16:22:56, той самий boot:

- Owner PID 4731, єдиний serial owner
- HOLD / DISARMED
- програмний STOP latched, `reset_available=false`
- inhibit YES
- brake PWM 999/999 APPLY, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`
- SA/SB/SC/SD вгору, стіки близько нейтралі
- `UGVB_HOLD_RX APPLY_ONLY`

Немає автоматичного відновлення команд тяги.
Lua cutoff на Pixhawk відсутня. Owner `UGVSTOPC1` live TX вимкнений.

## Підготовлена процедура live install

Live install лишається невиконаним. Підготовлено лише репозиторій.
Процедура: `DAY 42/LIVE-INSTALL-PROCEDURE.md`.

STOP cutoff входить через єдиний autoload `ugv_brake.lua`.
Кандидат: `DAY 42/stop_traction_cutoff/ugv_brake.lua`.
База: живий Lua `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf`.
`ugv_stop_cutoff.lua` не ставиться як другий autoload.
Кандидат зберігає APPLY на SERVO 94/95, ставить HOLD+DISARM, не робить ARM/RELEASE.

Owner TX: `start_hold_only.py` не вмикає `live_tx`.
Виклик `OwnerCutoffHook` підготовлений у `DAY 42/owner_candidate/hold_runner.py`,
у `owner_tick` після `brake.tick(fd)`.
Default `live_tx=false`. Увімкнення TX лише після окремого install і live-TX допуску.

PARAM_SET:
`DAY 30/web-direct-lua-install.py` параметри лише читає.
Якщо `UGVB_APPLY_ONLY=1` і `UGVB_SERVICE=0` уже стоять, заміна Lua можлива без PARAM_SET.
`DAY 30/install-web-release-15s.sh` робить PARAM_SET APPLY-only і без окремого допуску не використовується.

Lua restart і Owner restart вимагають PWM гальм 999/999 APPLY.
Під час restart останній APPLY PWM лишається на виході.

Read-only звірка живих файлів, без exclusive window:
boot `4e0a2473-5b51-4fec-9323-c2606cefbb1b`, Owner PID 4731.
Живі файли і служби не змінювались.

## Виконання допущеного install: STOPPED / BLOCKED

Оператор допустив виконання підготовленої процедури: заміна єдиного `ugv_brake.lua`, Owner update, Lua restart і Owner restart.
Live TX і PARAM_SET не допущені. ARM, RELEASE, STOP RESET, рух і фізичний STOP не виконувались.

Свіжий зріз перед рішенням, Pi UTC 16:29:57, uptime 778.40 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 4731, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Owner GET не містить `UGVB_APPLY_ONLY` / `UGVB_SERVICE`.
Коротке exclusive вікно лише `PARAM_REQUEST_READ`, без PARAM_SET, 16:30:34–16:30:38 UTC:

- `UGVB_APPLY_ONLY=1`
- `UGVB_SERVICE=0`
- PARAM_SET не потрібен і не виконувався

Owner після цього вікна: PID 4731 → 12227. HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999, TX OFF збережені.

Install зупинено до зміни живих файлів. Точні причини:

1. Процедура вимагає підтвердження, що фізичний STOP досяжний. У цьому допуску повторно названі: обидва механічні гальма затиснуті, ровер зафіксований, C/D ізольовані, оператор присутній. Досяжність фізичного STOP у цьому допуску не названа. Фізичний STOP не натискався.
2. Підготовлений Owner candidate на живому Pi не імпортується. `cutoff.py` вимагає `linear_controller`. У живому payload немає `linear_controller.py`. Пакетний імпорт `production_stop.owner_hook` FAIL. `hold_runner.py` ловить цю помилку і лишає `stop_cutoff=None`. Копіювання такого candidate не поставило б робочий Owner hook.

Живі файли Lua і Owner не змінювались:
- attested Lua `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf`
- `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- `start_hold_only.py` `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7`

Lua swap, Lua restart, Owner file update і live TX не виконувались.
`live_tx` лишився false.

Після STOP зріз Pi UTC 16:31:01, той самий boot:

- Owner PID 12227, єдиний serial owner
- HOLD / DISARMED
- програмний STOP latched, `reset_available=false`
- inhibit YES
- brake PWM 999/999 APPLY, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`
- SA/SB/SC/SD вгору, стіки близько нейтралі
- `UGVB_HOLD_RX APPLY_ONLY`

Немає автоматичного відновлення команд тяги.
Lua cutoff на Pixhawk відсутня. Owner hook на живому payload відсутній.

## Офлайн виправлення імпорту Owner candidate

Live install лишається невиконаним. Живі Lua/Owner файли не змінювались.

Read-only layout живого payload:
- `/var/lib/ugv-day30-4e59f5a/payload/owner/stop_latch_test/hold_runner.py`
- `/var/lib/ugv-day30-4e59f5a/payload/production_stop/` без `cutoff.py`, `owner_hook.py` і без `linear_controller.py`
- пошук `linear_controller.py` у payload, `/opt/ugv-disarm` і `/usr/local/libexec/ugv` порожній

Офлайн виправлення:
- `DAY 42/stop_traction_cutoff/cutoff.py` і `DAY 42/owner_candidate/production_stop/cutoff.py` більше не імпортують DAY 34 `linear_controller`
- лишилась локальна константа `DUTY_LIMIT = 0.02`
- duty ±0.02, steering 0, лише вперед/назад, auto-resume немає
- `live_tx=false`
- один cutoff механізм

Перевірка на Pi лише з `/tmp`, без запису в живий payload:
`production_stop.owner_hook.OwnerCutoffHook(live_tx=False)` імпортується, `live_tx=False`.

Опційний read-only зріз Pi UTC 16:32:05, той самий boot, Owner PID 12227:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, TX OFF, `movement_allowed=false`.
Exclusive window не відкривався.

Підтвердження, що фізичний STOP досяжний, ще чекає оператора.
Фізичний STOP не натискався.

## Повторно допущений live install: виконано

Оператор повторно допустив виконання `DAY 42/LIVE-INSTALL-PROCEDURE.md` після виправлення імпорту.
Фізичний STOP досяжний. Фізичний STOP не натискався.
Допущено: Owner candidate з `live_tx=false`, заміна єдиного `ugv_brake.lua`, Lua restart, Owner restart.
Не допущено і не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, live TX.

Свіжий зріз перед install, Pi UTC 16:33:30, uptime 991.52 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 12227, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Перед копіюванням candidate на Pi імпортувався: `PACKAGE_IMPORT_OK False`.
`UGVB_APPLY_ONLY=1` і `UGVB_SERVICE=0` уже стояли. PARAM_SET не виконувався.

Install 16:34:44–16:35:05 UTC за підготовленою процедурою:
- backup `/var/lib/ugv-day30-4e59f5a/day42-stop-cutoff-backup-20261213T163444Z`
- Owner candidate: `hold_runner.py` і `production_stop/{cutoff,wire,owner_cutoff,owner_hook}.py`
- `start_hold_only.py` не змінювався
- live hook import `LIVE_HOOK_IMPORT_OK False`
- Lua swap наявним `DAY 30/web-direct-lua-install.py`
- Lua SHA256 `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`
- `ugv_stop_cutoff.lua` не ставився
- live TX маркери відсутні

Після install зріз Pi UTC 16:35:08, Owner PID 15814:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, TX OFF, `movement_allowed=false`.

Коротке exclusive вікно 16:35:20–16:35:31 UTC:
- HEARTBEAT HOLD / DISARMED, `base_mode=1`
- servo1/3/4 = 1500/1500/1500
- servo5/6 = 999/999
- активний `/APM/scripts/ugv_brake.lua` SHA256 `fb6913cb…`, cutoff присутній
- `/APM/scripts/ugv_stop_cutoff.lua` відсутній
- PARAM_SET false, live TX false

Owner після restore: PID 16245, єдиний serial owner.
Фінальний зріз Pi UTC 16:35:35, той самий boot:
HOLD/DISARMED, STOP latched, inhibit, APPLY, TX OFF, `movement_allowed=false`.
SA/SB/SC/SD вгору. Немає автоматичного відновлення ARM/RELEASE/RESET/руху.

`live_tx` лишився false. Production cutoff ще не прийнятий як live motion path.

## Допущене увімкнення live TX: BLOCKED

Оператор допустив live TX STOP cutoff: маркери install/live-TX, `enable_live_tx()`, Owner restart, підтвердження `UGVSTOPC1`, збереження HOLD/DISARMED/APPLY.
Не допущено і не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, натискання фізичного STOP.
Фізичний STOP досяжний. Фізичний STOP не натискався.

Свіжий зріз перед рішенням, Pi UTC 16:37:56, uptime 1257.23 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 16245, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Read-only звірка підготовленого шляху live TX, без зміни живих файлів:
- Lua `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`
- `hold_runner.py` `ee895e8e7bc06715e31afb4e8cd2577ee65ef61c4ff81d1c782326e5a15dc9c5`
- `start_hold_only.py` `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7`
- hook імпортується, `LIVE_HOOK_IMPORT_OK False`
- маркери `/run/ugv-day42-stop-cutoff/` відсутні
- `enable_live_tx()` без маркерів відмовляє `LIVE_TX_ADMISSION_REQUIRED`

Увімкнення live TX зупинено до зміни живих файлів. Точна відсутня частина підготовленої процедури:

1. `DAY 42/LIVE-INSTALL-PROCEDURE.md` крок 8 називає маркери, `enable_live_tx()` і Owner restart.
2. Встановлений `hold_runner.py` створює `OwnerCutoffHook(..., live_tx=False)` і ніколи не викликає `enable_live_tx()`.
3. `start_hold_only.py` не вмикає `live_tx`.
4. `OwnerCutoffHook` відмовляє `live_tx=True` у конструкторі. Після Owner restart новий процес знову стартує з `live_tx=false`.
5. Немає живого call site, який увімкнув би cutoff TX і зберіг його після Owner restart.
6. Маркери плюс Owner restart лишили б `live_tx=false` і не дали б `UGVSTOPC1`.
7. Додати виклик `enable_live_tx()` у `hold_runner.py` означало б другий шлях, якого немає в підготовленій процедурі.

Тому маркери не створювались. `enable_live_tx()` на живому Owner не викликався. Owner restart не виконувався. Lua не змінювалась. Exclusive window не відкривався: live TX не вмикався, попередній PWM 1500/1500/1500 і гальма 999/999 лишаються останнім допущеним readback цього boot.

Після BLOCKED зріз Pi UTC 16:38:13, той самий boot:

- Owner PID 16245, єдиний serial owner
- HOLD / DISARMED
- програмний STOP latched, `reset_available=false`
- inhibit YES
- brake PWM 999/999 APPLY, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`
- SA/SB/SC/SD вгору, стіки близько нейтралі
- `UGVB_HOLD_RX APPLY_ONLY`

Немає автоматичного відновлення команд тяги.
`live_tx` лишився false. `UGVSTOPC1` live TX не підтверджений, бо TX не вмикався.

## Офлайн підготовка Owner call site live TX

Live TX на ровері не вмикався. Живі Lua/Owner файли і служби не змінювались.
Owner не перезапускався. PARAM_SET, ARM, RELEASE, STOP RESET, рух і фізичний STOP не виконувались.

Підготовлено той самий Owner механізм, без другого TX шляху:

- `DAY 42/owner_candidate/hold_runner.py` SHA256 `0dca7ef7288fb424dabe72161e7ac4ea6dc1d6da0f1a6d4a16a4977adc7215c1`
- `DAY 42/owner_candidate/production_stop/owner_hook.py` SHA256 `64bde2b02a058b814806efca1b78a4d312c543be4a0f912a6822f38c322d0d1f`
- call site: після `OwnerCutoffHook(..., live_tx=False)` startup викликає `maybe_enable_live_tx(stop_cutoff)`
- у `owner_tick`, перед `stop_cutoff.tick(fd)`, знову викликається `maybe_enable_live_tx(stop_cutoff)`
- `maybe_enable_live_tx()` викликає `enable_live_tx()` лише якщо існують обидва маркери:
  - `/run/ugv-day42-stop-cutoff/install-admitted`
  - `/run/ugv-day42-stop-cutoff/live-tx-admitted`
- без маркерів `live_tx` лишається false і `UGVSTOPC1` не пишеться
- конструктор і далі відмовляє `live_tx=True`
- `start_hold_only.py` не вмикає `live_tx`
- ExternalNav TX лишається окремим і має бути OFF
- cutoff TX після пізнішого enable — `UGVSTOPC1`

`DAY 42/LIVE-INSTALL-PROCEDURE.md` тепер містить цей call site, правило маркерів, Owner restart і підтвердження `UGVSTOPC1` зі збереженням HOLD/DISARMED/APPLY.

Тести: `DAY 42/test_stop_traction_cutoff.py` 21/21 PASS.
Без маркерів `live_tx=false` і немає `UGVSTOPC1`.
З маркерами викликається `enable_live_tx()` і `live_tx=true`.
Відсутня або застаріла evidence лишається CUTOFF.

Опційний read-only зріз Pi UTC 16:40:05, той самий boot, Owner PID 16245:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`.
Живий `hold_runner.py` лишився `ee895e8e…`. Живий `owner_hook.py` лишився `bdcec9f4…`.
Маркери live TX відсутні. Exclusive window не відкривався.

## Допущене увімкнення live TX: виконано

Оператор допустив deploy оновленого Owner candidate з `maybe_enable_live_tx()`, маркери install/live-TX, Owner restart і підтвердження `UGVSTOPC1`.
Lua не змінювалась. Не допущено і не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, натискання фізичного STOP.
ExternalNav TX лишився OFF.

Свіжий зріз перед deploy, Pi UTC 16:41:18, uptime 1459.96 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 16245, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Deploy 16:41:59–16:42:02 UTC за оновленою процедурою:
- backup `/var/lib/ugv-day30-4e59f5a/day42-live-tx-backup-20261213T164159Z`
- `hold_runner.py` `0dca7ef7288fb424dabe72161e7ac4ea6dc1d6da0f1a6d4a16a4977adc7215c1`
- `owner_hook.py` `64bde2b02a058b814806efca1b78a4d312c543be4a0f912a6822f38c322d0d1f`
- `cutoff.py` / `wire.py` / `owner_cutoff.py` без зміни hash
- `start_hold_only.py` не змінювався
- Lua `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8` не змінювалась
- маркери `/run/ugv-day42-stop-cutoff/install-admitted` і `live-tx-admitted` створені як root-файли
- Owner restart, PWM гальм 999/999 APPLY

Після deploy зріз Pi UTC 16:42:06, Owner PID 21003:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`.

`UGVSTOPC1` підтверджено на serial без другого serial owner:
- MAVLink2 `NAMED_VALUE_INT`, sys 255, comp 190, msgid 252, value 1
- після deploy 119 кадрів за 3 s від Owner PID 21003
- після exclusive restore 117 кадрів за 3 s від Owner PID 21938
- `live_tx=true` лише для STOP cutoff

Коротке exclusive вікно 16:42:54–16:42:57 UTC:
- HEARTBEAT HOLD / DISARMED, `base_mode=1`
- servo1/3/4 = 1500/1500/1500
- servo5/6 = 999/999
- PARAM_SET false, Lua не змінювалась

Owner після restore: PID 21938, єдиний serial owner.
Фінальний зріз Pi UTC 16:42:59, той самий boot:
HOLD/DISARMED, STOP latched, inhibit, APPLY, ExternalNav TX OFF, `movement_allowed=false`.
SA/SB/SC/SD вгору. Немає автоматичного відновлення ARM/RELEASE/RESET/руху.

## Допущена ізольована перевірка cutoff після live TX: поточний етап завершено

Оператор допустив ізольовану перевірку cutoff після live TX.
Не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, повтор фізичного аварійного STOP.
C/D лишались ізольовані. Фізичний STOP не натискався.
Ця DISARMED-перевірка не є допуском першого ручного прогону.

Свіжий зріз перед перевіркою, Pi UTC 16:45:23, uptime 1704.37 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 21938, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |
| `UGVSTOPC1` | присутній, 122 кадри за 3 s |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Baseline exclusive PWM: servo1/3/4=1500/1500/1500, servo5/6=999/999, HOLD/DISARMED.
Перший post-restore `guarded_sample` не пройшов через свіжість одразу після restore.
Наступний зріз Pi UTC 16:45:42 підтвердив Owner PID 24007, HOLD/DISARMED, STOP latch, APPLY.
На цьому зрізі лівий стік уже був уперед: CH3=2011.

Лівий стік уперед:
- CH3=2011 до і після exclusive PWM
- servo1/3/4 лишились 1500/1500/1500
- servo5/6 лишились 999/999
- HOLD/DISARMED, STOP latch, APPLY, `movement_allowed=false`
- `UGVSTOPC1` лишився присутнім після restore, 119 кадрів за 3 s
- Owner після restore PID 24727

Лівий стік назад:
- перше вікно 90 s, CH3 лишався 2011
- одна повторна перевірка, CH3=2011
- продовження 90 s і повтор 40 s, CH3 лишався 2011
- нове вікно 120 s з 16:51:23: CH3 лишався 2011 до 16:52:47
- о 16:52:49 CH3 пішов з 2011 на 1496; reverse тоді не спостерігався
- вікно 120 s з нейтралі 16:54:39–16:56:39: CH3 лишався 1496
- о 16:57:08 лівий стік уже був назад: CH3=988
- до exclusive PWM 16:57:13: CH3=988
- exclusive PWM на reverse, Pi UTC 16:57:18: servo1/3/4=1500/1500/1500, servo5/6=999/999, HOLD/DISARMED
- Owner після restore PID 37234
- після PWM 16:57:23: CH3=988
- HOLD/DISARMED, STOP latch, APPLY, `movement_allowed=false` під час reverse лишились

Нейтраль і відсутність автоматичного відновлення:
- лівий стік повернувся в нейтраль після уперед: CH3=1496 з 16:52:49
- exclusive PWM на спостереженій нейтралі після уперед, Pi UTC 16:53:53: servo1/3/4=1500/1500/1500, servo5/6=999/999, HOLD/DISARMED
- Owner після того restore PID 33477
- після restore, Pi UTC 16:53:59: HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=1496
- SA/SB/SC/SD вгору
- `UGVSTOPC1` лишився присутнім, 119 кадрів за 3 s
- автоматичного ARM/RELEASE/RESET/руху після повернення лівого стіка в нейтраль після уперед не було
- перше вікно нейтралі після reverse 90 s з 16:57:23: CH3 лишався 988
- о 16:59:44 лівий стік повернувся в нейтраль після reverse: CH3=1480, потім CH3=1491
- exclusive PWM на нейтралі після reverse, Pi UTC 16:59:54: servo1/3/4=1500/1500/1500, servo5/6=999/999, HOLD/DISARMED
- Owner після restore PID 40240
- після restore, Pi UTC 16:59:59 і 17:00:00: HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=1491
- `UGVSTOPC1` лишився присутнім, 119 кадрів за 3 s
- автоматичного ARM/RELEASE/RESET/руху після повернення лівого стіка в нейтраль після reverse не було

Зріз після reverse PWM і очікування нейтралі, Pi UTC 16:59:00, той самий boot, Owner PID 37234:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=988, SA/SB/SC/SD вгору, `UGVSTOPC1` 120 кадрів за 3 s.

Поточний зріз завершення етапу після переривання, Pi UTC 17:05:50, той самий boot, Owner PID 40240:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=1491, SA/SB/SC/SD вгору, `sudo -n true` PASS, `UGVSTOPC1` 117 кадрів за 3 s.
Повторного exclusive PWM на цьому зрізі не було: нейтральний PWM після reverse уже записаний о 16:59:54.
Уже записані baseline, уперед, reverse і нейтраль після уперед повторно не виконувались.

Зріз після reverse recheck, Pi UTC 16:47:57, той самий boot, Owner PID 24727:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=2011, `UGVSTOPC1` 117 кадрів за 3 s.

PWM лишається командою DISARMED нейтралі, не виміром duty VESC.

## Реалізовані зміни

Офлайн-пакет і допущений live install з `live_tx=false`:

- `DAY 42/stop_traction_cutoff/cutoff.py` — fail-closed рішення для обох VESC
- `DAY 42/stop_traction_cutoff/wire.py` — Owner `NAMED_VALUE_INT` `UGVSTOPC1`
- `DAY 42/stop_traction_cutoff/owner_cutoff.py` — Owner tick, `live_tx=false`
- `DAY 42/stop_traction_cutoff/owner_hook.py` — Owner hook, TX лише після пізнішого допуску
- `DAY 42/stop_traction_cutoff/ugv_brake.lua` — єдиний autoload кандидат: гальма APPLY + HOLD/DISARM
- `DAY 42/stop_traction_cutoff/ugv_stop_cutoff.lua` — довідковий контракт, не другий autoload
- `DAY 42/stop_traction_cutoff/live_install_plan.py` — офлайн planner, live install NOT_RUN
- `DAY 42/owner_candidate/` — кандидат `hold_runner.py` з call site `maybe_enable_live_tx()`, незмінений launcher, production_stop modules
- `DAY 42/LIVE-INSTALL-PROCEDURE.md` — підготовлена процедура, включно з live-TX call site і маркерами
- `DAY 42/stop_traction_cutoff/isolated_check.py` — підготовка ізольованої перевірки
- `DAY 42/test_stop_traction_cutoff.py` — 21/21 PASS, включно з імпортом hook без `linear_controller` і правилом маркерів live TX

Після допуску Owner і Lua встановлені з `live_tx=false`. Пізніший допуск увімкнув cutoff `UGVSTOPC1`. `--first-motion-traction` не вмикався.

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
| Owner | PID 40240 після neutral exclusive restore після reverse, єдиний serial owner |
| Live install cutoff | виконано, потім допущений live TX |
| Lua cutoff на Pixhawk | встановлено в єдиному `ugv_brake.lua`, Lua не змінювалась під час live TX |
| Owner hook | оновлений candidate з `maybe_enable_live_tx()` |
| Owner `UGVSTOPC1` live TX | увімкнено; кадри підтверджені на serial |
| ExternalNav TX | OFF, sent 0 |
| `UGVB_APPLY_ONLY` / `UGVB_SERVICE` | 1 / 0, PARAM_SET не виконувався |
| Прийняття production cutoff | не прийнято як дозволений рух |

## Офлайн persist і production traction

- `DAY 42/stop_traction_cutoff/persist.py` — постійний fail-closed install/readiness
- `/run` маркери лишаються лише поточним boot-допуском і не є persist proof
- після reboot валідний persist відновлює лише cutoff TX `UGVSTOPC1`; тяга і рух лишаються закритими
- production traction взято з готового `DAY 42/first-motion/` шляху Owner `UGVTRACTN1` і DAY 34 linear-motion
- `OwnerTractionTransport.publish` не обходить STOP cutoff
- втрата Owner, RC, телеметрії або movement permission = milliduty 0
- native MANUAL не відновлює тягу, поки cutoff активний; розв’язання HOLD+DISARM плюс cutoff
- `--first-motion-traction` у launcher не вмикається; candidate attach вимагає `stop_cutoff`
- duty ±0.02, steering 0, лише вперед/назад, без auto-resume
- STOP RESET у production traction path заборонений

Тести: `DAY 42/test_stop_traction_cutoff.py` 28/28 PASS.

## Допущений live persist STOP cutoff: виконано

Оператор допустив live persist на boot `4e0a2473-5b51-4fec-9323-c2606cefbb1b`.
Фізично підтверджено: ровер зафіксований, гальма затиснуті, C/D ізольовані, фізичний STOP досяжний, оператор присутній.
Фізичний STOP не натискався. Lua не змінювалась. PARAM_SET не виконувався. Reboot не виконувався.
Не виконувалось: ARM, RELEASE, STOP RESET, рух, `--first-motion-traction`.

Свіжий зріз перед deploy, Pi UTC 17:20:28, uptime 3809.57 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 40240, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1491, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `sudo -n true` | PASS |
| `--first-motion-traction` | не в командному рядку Owner |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Deploy 17:21:04–17:21:06 UTC за `DAY 42/PERSIST-CUTOFF-PROCEDURE.md`:
- backup `/var/lib/ugv-day30-4e59f5a/day42-persist-backup-20261213T172104Z`
- `hold_runner.py` `e0f7ac9d415258402b7fe2f22fecb11f329db858d7b95badb98e80b59073ed1d`
- `owner_hook.py` `5e9e7808f7e6d5aace57c5023442faadeafe2004d0357522f00acbe2a08802a4`
- `cutoff.py` `4e41e701fe0c413f9c79a11003b853189d24ab9d385421c20655b617f750a636`
- `persist.py` `f250f9942953b2817d16b38e57689c51895ae99aed0de920263a09d6d38e5df0`
- `wire.py` / `owner_cutoff.py` без зміни hash
- `start_hold_only.py` не змінювався
- Lua `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8` не змінювалась
- persist `/var/lib/ugv-day42-stop-cutoff/install-record` і `readiness` записані як root-файли
- `/run` маркери лишились лише як поточний boot-допуск
- Owner restart HOLD-only, PWM гальм 999/999 APPLY

Persist зміст:
- `install-record`: `STOP_CUTOFF_INSTALLED`, `wire=UGVSTOPC1`, `motion=BLOCKED`, `traction=BLOCKED`, `auto_resume=0`
- `readiness`: `CUTOFF_INSTALLED_READY`, `motion=BLOCKED`, `traction=BLOCKED`, `live_motion=BLOCKED`

Після deploy зріз Pi UTC 17:21:12, Owner PID 54241:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`.
Єдиний serial owner `/dev/ttyACM1`. `--first-motion-traction` не увімкнений.

`UGVSTOPC1` підтверджено на serial без другого serial owner:
- MAVLink2 `NAMED_VALUE_INT`, sys 255, comp 190, msgid 252, value 1
- 87 кадрів за 3 s від Owner PID 54241
- `live_tx=true` лише для STOP cutoff
- persist install підтверджено, motion не допущений

Процедури:
- `DAY 42/PERSIST-CUTOFF-PROCEDURE.md` — live persist виконано; reboot check: persist збережено, `UGVSTOPC1` підтверджено після `sudo -v`
- `DAY 42/ISOLATED-REAL-OUTPUT-CHECK.md` — DISARMED stick/PWM етап завершено; DUTY_NOT_OBSERVED; перший прогін не допущений
- `DAY 42/DRIVE-ACCEPTANCE-ACTIONS.md` — мінімальний список, перший прогін не стартує

## Допущений reboot persistence check: WAITING_FOR_OPERATOR_REBOOT

Оператор допустив reboot persistence check. Reboot виконує лише оператор.
Агент reboot, power-cycle і відновлення живлення не робив.
Фізичний STOP не натискався.
Не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, `--first-motion-traction`, Lua swap, live TX enable, зміна файлів Owner.

Коротке вікно probe 17:25:01–17:26:34 UTC, 10 спроб:
- SSH лишався доступним на всіх спробах
- ping PASS
- boot лишився `4e0a2473-5b51-4fec-9323-c2606cefbb1b`
- Owner PID лишився 54241
- SSH drop не спостерігався
- новий boot ID не з’явився

Статус: `WAITING_FOR_OPERATOR_REBOOT`.
Перевірку persist після reboot не розпочато.
Старі `/run` маркери не використовувались як постійний доказ.
`UGVSTOPC1` після reboot не перевірявся, бо нового boot немає.
Live TX не вмикався.

Останній підтверджений зріз лишається post-deploy на старому boot, Pi UTC 17:21:12:
HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, Owner PID 54241, `UGVSTOPC1` 87 кадрів за 3 s.
Цей зріз не є reboot persistence proof.

## Допущений reboot persistence check: persist збережено, UGVSTOPC1 не підтверджено

Оператор підтвердив, що reboot виконано. Агент reboot, power-cycle і відновлення живлення не робив.
Фізичний STOP не натискався.
Не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, `--first-motion-traction`, Lua swap, live TX enable, зміна файлів Owner.

Перший SSH після підтвердження оператора: новий boot уже був видимий.
Попередній boot `4e0a2473-5b51-4fec-9323-c2606cefbb1b` не використовувався як persistence proof.

Read-only зріз, Pi UTC 17:22:26, uptime 18.48 s:

| Перевірка | Результат |
| --- | --- |
| SSH | PASS, `ugvs2@192.168.110.60` |
| Pi boot | `b1efeac9-4748-4679-8426-54d46ab4f252` |
| Попередній boot | `4e0a2473-5b51-4fec-9323-c2606cefbb1b` |
| Owner | PID 967, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| Gateway | PID 969 |
| Auth | PID 1602 |
| FC | HOLD / DISARMED, firmware 4.7.2 |
| Програмний STOP | latched, `reset_available=false`, GPIO17 FRONT=`RELEASED` |
| Inhibit | YES |
| Movement | `movement_allowed=false` |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| ELRS | present/enabled/health=true, `rc_state=FRESH` |
| Канали | CH1=1500, CH2=1500, CH3=1491, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `--first-motion-traction` | не в командному рядку Owner |
| `sudo -n true` | FAIL, password required |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Persist після reboot:
- `/var/lib/ugv-day42-stop-cutoff/install-record` присутній, root, тіло валідне
- `/var/lib/ugv-day42-stop-cutoff/readiness` присутній, root, тіло валідне
- `install-record`: `STOP_CUTOFF_INSTALLED`, `wire=UGVSTOPC1`, `motion=BLOCKED`, `traction=BLOCKED`, `auto_resume=0`
- `readiness`: `CUTOFF_INSTALLED_READY`, `motion=BLOCKED`, `traction=BLOCKED`, `live_motion=BLOCKED`
- `/run/ugv-day42-stop-cutoff/` відсутній. Це очікувано і не є відмовою persist.

Живі Owner файли без зміни hash:
- `hold_runner.py` `e0f7ac9d415258402b7fe2f22fecb11f329db858d7b95badb98e80b59073ed1d`
- `owner_hook.py` `5e9e7808f7e6d5aace57c5023442faadeafe2004d0357522f00acbe2a08802a4`
- `cutoff.py` `4e41e701fe0c413f9c79a11003b853189d24ab9d385421c20655b617f750a636`
- `persist.py` `f250f9942953b2817d16b38e57689c51895ae99aed0de920263a09d6d38e5df0`
- `start_hold_only.py` `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7`
- Lua не змінювалась. Hash `candidate.lua` на цьому зрізі не читався: потрібен `sudo -n`.

`UGVSTOPC1` після reboot не спостерігався.
Причина: serial observe потребує `sudo -n`, а `sudo -n` вимагає пароль.
Обходу пароля не було. Оператор має виконати `sudo -v`, якщо потрібне підтвердження `UGVSTOPC1`.
Live TX не вмикався. Відсутність підтвердженого `UGVSTOPC1` записана чесно.

Немає автоматичного ARM: `pixhawk_disarmed=true`.
Немає автоматичного RELEASE: `brake_release=HOLD`.
Немає автоматичного STOP RESET: `reset_available=false`.
Немає дозволу руху: `movement_allowed=false`.
Тяга лишається заблокованою. `--first-motion-traction` вимкнений.

## Допущене підтвердження UGVSTOPC1 після sudo -v

Оператор підтвердив, що на boot `b1efeac9-4748-4679-8426-54d46ab4f252` виконав `sudo -v`.
Повторна перевірка агента: `sudo -n true` PASS. Обходу пароля не було.
Агент reboot не робив. Live TX не вмикався. `/run` маркери не створювались. Файли Owner не змінювались.
Не виконувалось: ARM, RELEASE, STOP RESET, рух, PARAM_SET, `--first-motion-traction`, Lua swap, фізичний STOP.

Повторний read-only зріз, Pi UTC 17:29:35, uptime 131.54 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `b1efeac9-4748-4679-8426-54d46ab4f252` |
| Owner | PID 967, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1491, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| `--first-motion-traction` | не в командному рядку Owner |
| `sudo -n true` | PASS |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Persist лишився валідним:
- `install-record`: `STOP_CUTOFF_INSTALLED`, `wire=UGVSTOPC1`, `motion=BLOCKED`, `traction=BLOCKED`, `auto_resume=0`
- `readiness`: `CUTOFF_INSTALLED_READY`, `motion=BLOCKED`, `traction=BLOCKED`, `live_motion=BLOCKED`
- `/run/ugv-day42-stop-cutoff/` відсутній. Маркери не відтворювались.

`UGVSTOPC1` підтверджено на serial без другого serial owner:
- MAVLink2 `NAMED_VALUE_INT`, sys 255, comp 190, msgid 252, value 1
- 41 кадр за 3 s від Owner PID 967, thread 1478
- `UGVBRAKE03` 21 кадр за те саме вікно
- cutoff TX відновився з persist після reboot
- live TX у цьому запуску не вмикався

Тяга лишається заблокованою. `--first-motion-traction` вимкнений.
Немає автоматичного ARM/RELEASE/RESET/руху.

## Допущена ізольована перевірка реального VESC duty: BLOCKED

Оператор допустив ізольовану перевірку реального VESC duty з фізично ізольованими C/D.
ARM, RELEASE, STOP RESET, рух і фізичний STOP не допущені і не виконувались.
Це новий boot `b1efeac9-4748-4679-8426-54d46ab4f252`.

`DAY 42/ISOLATED-REAL-OUTPUT-CHECK.md` не вимагає ARM і не вимагає руху для DISARMED спостереження.
Кроки нейтралі, лівого стіка уперед і лівого стіка назад лишаються DISARMED.
Вимірюваний traction output ±0.02 названий лише як пізніший окремий допуск.

Перевірку зупинено до live дій. Точна причина: процедура вимагає свіже фізичне підтвердження на цьому допуску.
У поточному допуску названо лише C/D фізично ізольовані.
Не названо на цьому новому boot:
- ровер зафіксований
- обидва гальма фізично затиснуті
- фізичний STOP досяжний
- оператор присутній

Останній відомий фізичний стан з раніше сьогодні не переносився як підтвердження нового boot.
Підтвердження не вигадувалось.

Live SSH зріз, exclusive window, спостереження лівого стіка і правого стіка, PWM і duty VESC у цьому запуску не виконувались.
Duty VESC не спостерігався. PWM не є duty.
`--first-motion-traction` не вмикався. PARAM_SET не виконувався. Фізичний STOP не натискався.
SA/SB/SC/SD у цьому запуску не знімались: перевірка зупинена до live дій.

Статус: BLOCKED / NOT RUN.

## Допущена ізольована перевірка реального VESC duty: baseline записано, duty не спостерігався

Оператор підтвердив на boot `b1efeac9-4748-4679-8426-54d46ab4f252`:
ровер зафіксований, обидва гальма фізично затиснуті, C/D ізольовані, фізичний STOP досяжний, оператор присутній.
Фізичний STOP не натискався.
ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction` не виконувались.

Свіжий зріз перед baseline, Pi UTC 17:32:16, uptime 292.70 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `b1efeac9-4748-4679-8426-54d46ab4f252` |
| Owner | PID 967, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1490, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| Persist | валідний, `traction=BLOCKED`, `motion=BLOCKED` |
| `UGVSTOPC1` | 86 кадрів за 3 s |
| `sudo -n true` | PASS |
| `--first-motion-traction` | не в командному рядку Owner |

SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.

Baseline нейтраль, Pi UTC 17:32:45: HOLD/DISARMED, STOP latch, inhibit, APPLY, TX OFF, `movement_allowed=false`, CH3=1490.

Шлях спостереження duty VESC:
- HTTP Owner API не містить duty, VESC, milliduty, `UGVTRACTN`
- окремого VESC USB/UART немає: лише Pixhawk `/dev/ttyACM0` і `/dev/ttyACM1`
- CAN інтерфейсів немає
- процесів duty/VESC немає
- `--first-motion-traction` вимкнений
- exclusive `SERVO_OUTPUT_RAW` лишається PWM, не duty
- ARM і рух не відкривають наявний DISARMED шлях виміру duty, бо такого шляху немає

Duty VESC не спостерігався. PWM не є duty. Exclusive PWM window у цьому запуску не відкривався.

Перше вікно очікування лівого стіка уперед 17:32:49–17:34:18 UTC, 90 s:
CH3 лишався 1490–1491. Лівий стік уперед не спостерігався.
HOLD/DISARMED, STOP latch, inhibit, APPLY, TX OFF, `movement_allowed=false` збережені.
Після вікна зріз Pi UTC 17:34:24: той самий boot, Owner PID 967, CH3=1490, SA/SB/SC/SD вгору.

Статус після першого вікна: IN PROGRESS. Baseline нейтраль записано.

## Лівий стік уперед

Короткий зріз перед вікном, Pi UTC 17:35:06: HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=1490, SA/SB/SC/SD вгору, `sudo -n true` PASS.

Вікно 17:35:20–17:35:36 UTC: CH3 пішов з 1490 на 2011. Лівий стік уперед спостерігався.
До exclusive PWM, Pi UTC 17:35:40: CH3=2011, HOLD/DISARMED, STOP latch, APPLY.

Exclusive `SERVO_OUTPUT_RAW` 17:35:44–17:35:49 UTC, поки лівий стік уперед:
- HEARTBEAT HOLD / DISARMED, `base_mode=1`
- servo1/3/4 = 1500/1500/1500
- servo5/6 = 999/999
- PARAM_SET false, Lua не змінювалась
- Owner restore PID 967 → 9781

Після restore, Pi UTC 17:35:53: HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=2011.
SA/SB/SC/SD вгору. Правий стік близько нейтралі.
`UGVSTOPC1` 79 кадрів за 3 s від Owner PID 9781.
Тяга лишається заблокованою. `--first-motion-traction` вимкнений.

PWM 1500 при CH3=2011 є DISARMED командою, не виміром duty VESC.
DUTY_NOT_OBSERVED: DISARMED шлях виміру duty відсутній.

## Лівий стік назад

Короткий зріз перед вікном, Pi UTC 17:36:25: CH3=2011, HOLD/DISARMED, STOP latch, APPLY.
Вікно reverse 17:36:34–17:36:35 UTC: CH3 пішов 1491 → 988. Лівий стік назад спостерігався.
До exclusive PWM, Pi UTC 17:36:39: CH3=988, HOLD/DISARMED, STOP latch, APPLY.

Exclusive `SERVO_OUTPUT_RAW` 17:36:44–17:36:48 UTC, поки лівий стік назад:
- HEARTBEAT HOLD / DISARMED, `base_mode=1`
- servo1/3/4 = 1500/1500/1500
- servo5/6 = 999/999
- PARAM_SET false, Lua не змінювалась
- Owner restore PID 9781 → 10722

Після restore, Pi UTC 17:36:51: HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=988.
SA/SB/SC/SD вгору. Правий стік близько нейтралі.
`UGVSTOPC1` 82 кадри за 3 s від Owner PID 10722.
Тяга лишається заблокованою. `--first-motion-traction` вимкнений.

PWM 1500 при CH3=988 є DISARMED командою, не виміром duty VESC.
DUTY_NOT_OBSERVED.

Вікно нейтралі після reverse 17:36:57–17:38:57 UTC, 120 s: CH3 лишався 988. Нейтраль тоді не спостерігалась.
Після вікна зріз Pi UTC 17:39:02: HOLD/DISARMED, STOP latched, inhibit, APPLY, TX OFF, `movement_allowed=false`, CH3=988, Owner PID 10722.
Автоматичного ARM/RELEASE/RESET/руху під час утримання лівого стіка назад не було.

## Нейтраль після reverse і завершення DISARMED етапу

Короткий зріз, Pi UTC 17:39:31: CH3=1495. Лівий стік повернувся в нейтраль.
До exclusive PWM, Pi UTC 17:39:39: CH3=1495, HOLD/DISARMED, STOP latch, APPLY.

Exclusive `SERVO_OUTPUT_RAW` 17:39:43–17:39:47 UTC, поки лівий стік нейтраль:
- HEARTBEAT HOLD / DISARMED, `base_mode=1`
- servo1/3/4 = 1500/1500/1500
- servo5/6 = 999/999
- PARAM_SET false, Lua не змінювалась
- Owner restore PID 10722 → 14112

Після restore, Pi UTC 17:39:51: HOLD/DISARMED, STOP latched, inhibit, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`, CH3=1495.
SA/SB/SC/SD вгору. Лівий стік і правий стік близько нейтралі.
`UGVSTOPC1` 84 кадри за 3 s від Owner PID 14112.
Persist валідний: `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0`.
`--first-motion-traction` вимкнений.

Немає автоматичного ARM: `pixhawk_disarmed=true`.
Немає автоматичного RELEASE: `brake_release=HOLD`.
Немає автоматичного STOP RESET: `reset_available=false`.
Немає дозволу руху: `movement_allowed=false`.
Після повернення лівого стіка в нейтраль після reverse auto-resume не спостерігався.

PWM 1500 на нейтралі, уперед і назад є DISARMED командою, не виміром duty VESC.
DUTY_NOT_OBSERVED: DISARMED шлях виміру duty не з’явився.

Статус етапу: DISARMED stick/PWM спостереження записані. Duty VESC не спостерігався. Перший ручний прогін не допущений.

## Підготовка подачі живлення VESC C/D

Обидва VESC зараз фізично знеструмлені.
У цьому запуску живлення не подавалось.
DISARMED stick checks, TX map, ELRS map, USB/HOLD аудити і фізичний STOP не повторювались.
ARM, RELEASE, STOP RESET і рух не виконувались.

Короткий read-only зріз, Pi UTC 17:42:47, uptime 923.01 s:

| Перевірка | Результат |
| --- | --- |
| Pi boot | `b1efeac9-4748-4679-8426-54d46ab4f252` |
| Owner | PID 14112, NRestarts 0, active/running, єдиний serial owner `/dev/ttyACM1` |
| FC | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` |
| Inhibit | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Movement | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| Persist | валідний, `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0` |
| `UGVSTOPC1` | 80 кадрів за 3 s |
| `--first-motion-traction` | не в командному рядку Owner |
| `sudo -n true` | PASS |

Канали відповідають SA/SB/SC/SD вгору і нейтралі лівого стіка та правого стіка.
Stick checks у цьому запуску не виконувались.

Підготовлено:
- `DAY 42/VESC-POWER-ON-PROCEDURE.md`
- `DAY 42/VESC-TELEMETRY-INTERFACE.md`
- `DAY 42/DRIVE-ACCEPTANCE-PROCEDURE.md`

Наявного live-інтерфейсу телеметрії VESC немає: duty cycle, RPM, motor current, battery current, fault codes VESC не спостерігаються.
Найближчі наявні шляхи — Pixhawk PWM команди, Owner brake PWM, `UGVSTOPC1` і програмний `DUTY_LIMIT = 0.02`. Це не телеметрія VESC.
`SERVO_OUTPUT_RAW` / PWM не є duty.

Програмний ліміт команди ±0.02 підтверджується з установленого Owner `cutoff.py` без запуску моторів.
Фактичний ліміт VESC ±0.02 без запуску моторів вимагає живлення VESC і читання конфігурації або телеметрії. VESC Tool на Pi відсутній. Фактичний ліміт VESC не підтверджений.

## Допуск подачі живлення VESC C/D: програмний зріз після вікна очікування

Оператор допустив подачу живлення на boot `b1efeac9-4748-4679-8426-54d46ab4f252` і підтвердив фізичні передумови.
Агент живлення не подавав. Лише оператор мав подати живлення.
DISARMED stick checks, ARM, RELEASE, STOP RESET, рух, PARAM_SET, `--first-motion-traction` і фізичний STOP не виконувались.

Коротке вікно очікування: 60 s, потім ще 45 s. Багатохвилинного циклу не було.
Pi SSH лишився доступним. Це очікувано: живлення VESC окреме від Pi.

Pre-power baseline, Pi UTC 17:45:44: той самий boot, USB лише hub/диск/Pixhawk6C, CAN відсутній.

Post-power зріз 1, Pi UTC 17:46:48, uptime 1164.49 s.
Post-power зріз 2, Pi UTC 17:47:44, uptime 1219.97 s.

| Перевірка | Зріз 1 | Зріз 2 |
| --- | --- | --- |
| Pi boot | `b1efeac9-4748-4679-8426-54d46ab4f252` | той самий |
| Owner | PID 14112, NRestarts 0, єдиний serial owner `/dev/ttyACM1` | той самий PID 14112 |
| FC | HOLD / DISARMED | HOLD / DISARMED |
| Програмний STOP | latched, `reset_available=false` | latched, `reset_available=false` |
| Inhibit | YES | YES |
| Brake PWM | 999/999 APPLY, `brake_release=HOLD` | 999/999 APPLY, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 | OFF, sent 0 |
| Movement | `movement_allowed=false` | `movement_allowed=false` |
| Канали | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 | ті самі |
| Persist | валідний, `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0` | валідний |
| `UGVSTOPC1` | 80 кадрів за 3 s | 81 кадр за 3 s |
| `--first-motion-traction` | не в командному рядку Owner | не в командному рядку Owner |
| `sudo -n true` | PASS | PASS |

Канали відповідають SA/SB/SC/SD вгору і нейтралі лівого стіка та правого стіка.
Stick checks не повторювались.
Немає автоматичного ARM/RELEASE/STOP RESET/руху.
Мотори без команди: DISARMED, `movement_allowed=false`.
Exclusive `SERVO_OUTPUT_RAW` не відкривався. PWM не є duty.

Чи з’явилось живлення VESC на Pi: ні.
USB після вікна той самий, що до вікна: hub, MyUSB Drive, Holybro Pixhawk6C.
Нового VESC USB, `ttyUSB`, CAN і VESC-процесу немає.
`dmesg` USB-події лише з boot 17:27. Нових USB attach після 17:45 немає.
HTTP Owner API і далі без duty, RPM, motor current, battery current, fault codes VESC.
VESC Tool відсутній. Конфігурацію VESC прочитати нічим.

Програмний зріз не показує команду руху. Фізичний рух коліс агент не спостерігав.
Якщо оператор бачить рух коліс — оператор має використати фізичний аварійний STOP.

Статус живлення VESC з боку Pi: не підтверджено.
Потрібне фізичне підтвердження оператора, що живлення C/D подано.
DUTY_NOT_OBSERVED.

## Залишкові блокери

- Подача живлення VESC C/D з боку Pi не підтверджена. Потрібне фізичне підтвердження оператора.
- Наявного live-інтерфейсу телеметрії VESC немає і після вікна очікування він не з’явився.
- DUTY_NOT_OBSERVED. PWM не є duty. Фактичний ліміт VESC duty ±0.02 не підтверджений.
- Production traction інтегрована офлайн і не встановлена як live motion path. `--first-motion-traction` вимкнений.
- Production cutoff не прийнятий як дозволений рух.
- `native_elrs_interlock=UNVERIFIED`.
- `physical_drive_interlocked=false`.
- LIVE MOTION лишається BLOCKED.
- Перший ручний прогін не допущений.

## Наступний практичний крок

Оператор фізично підтверджує, чи подано живлення на VESC C/D: індикація регуляторів або виміряна напруга, без ARM і без руху.
Платформа лишається закріпленою, тяга заблокованою, мотори без команди.
Якщо колеса рухаються — фізичний аварійний STOP.
PWM не є duty.
Перший ручний прогін не починати.

Лишається забороненим: ARM, RELEASE, STOP RESET, рух, PARAM_SET, safety bypass, повтор фізичного STOP, `--first-motion-traction`, live TX enable без нового допуску, зміна файлів Owner, reboot агентом, подача живлення VESC агентом.

LIVE MOTION: BLOCKED.
