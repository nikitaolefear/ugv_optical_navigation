# FIRST CONTROLLED RUN — офлайн-патч Owner (29.11.2026)

База: GitHub `984e11db393412397e456f507148672c5e5bd1c8`, комбінований кандидат `DAY 27/mvp-ekf3-xy/combined`.

Відтворено офлайн: baseline приватного архіву, потім `b2-log-overlay/integration.patch`. Усі 14 хешів `combined/BASE.sha256` збіглися. Далі накладено `owner.patch` та `ekf_xy.py`. Патч `first-run.patch` накладається поверх комбінованого кандидата. Хеші його бази — у `COMBINED-BASE.sha256`.

Змінено 3 файли: `diagnostics.py`, `externalnav.py`, `hold_runner.py`. Нових модулів немає. Наявні guards не послаблено.

## 1. Заміна HOME (`--local-ekf-bench-action home`)
Відновлено гілку HOME зі Stage2 (`0783e1f`). Вона входить у наявну одноразову дію local EKF: той самий guard `local_ekf_safe`, той самий claim `local-ekf-<boot>-home`, той самий TX-off HOLD-only профіль. Профіль і далі виключає місії, planar TX та гальмівні IPC, окрім APPLY.

Послідовність:
1. REQUEST ID49. Значення має бути 45°/15°/0. Origin ніколи не записується.
2. REQUEST ID242, щоб зафіксувати попередню HOME.
3. Якщо попередня HOME відрізняється або відсутня — `COMMAND_INT DO_SET_HOME` (frame GLOBAL, param1=0, координати origin).
4. ACK, адресований Owner 255/190.
5. Окремий REQUEST ID242: HOME має дорівнювати origin.
6. Окремий REQUEST ID49: origin не змінився.
7. Стан `HOME_CONFIRMED`.

Якщо HOME уже збігається, запису немає, але перечитування обох значень виконується. Будь-яке з наступного дає terminal BLOCKED без повтору:
- розбіжність значень;
- ACK≠ACCEPTED;
- таймаут 3 с;
- зміна епохи Owner;
- втрата guard;
- використаний claim.

Попередня HOME видна в `/api/owner-diagnostics` як `local_ekf_home_before_raw`.

Чим відрізняється від Stage2: там при наявній HOME спрацьовувало `BLOCKED_HOME_CHANGED`. Тепер заміна дозволена, але лише після підтвердженого origin і з подвійним незалежним readback.

## 2. Runtime LOCAL_POSITION_NED (`--local-position-interval-us 100000|0`)
Один запит `MAV_CMD_SET_MESSAGE_INTERVAL` (511), param1=32, param2=100000 мкс, лише при свіжому DISARMED HEARTBEAT і без незавершеної команди. Після ACK — `ACK_ACCEPTED`, `ACK_REJECTED` або `ACK_TIMEOUT` за 3 с, без повтору.

`/api/owner-diagnostics.local_position_rate` показує:
- стан запиту;
- фактичну частоту за `time_boot_ms` автопілота (останні 21 зразок, скидається при reboot FC або зміні епохи).

Повернення до стандартної частоти: той самий профіль з `0` або перезавантаження FC.

Обмеження: дозволено лише в HOLD-only navigation-readback Owner. Операторські профілі B1/B2/B2-LOG і далі не мають жодних записів (парсер відхиляє).

## 3. Точна причина BLOCKED у MISSION_PREVIEW
`MissionOwner.command` → `_upload_navigation_valid()` → `nav.alignment_check()` = `externalnav.alignment_verified()` → `alignment_record()` повертає False. Тому з'являється текст «Вирівнювання, свіжість пози або стан ExternalNav не підтверджені». Це збігається з `alignment_verified=false` в ISOLATED-PREPARATION.

Запис `/etc/ugv-externalnav/alignment-verified.json` має бути:
- root, не writable group/other, не symlink;
- `camera_mount_verified=true` і `mapped_markers_verified=true`;
- `boot_id` поточного boot;
- sha256 файлів `camera_calibration_fisheye.npz`, `rover_config.json` і `marker_map.json` (з `nav_mission` додатково `pose_transform_2d.py`) мають збігатися.

Офлайн не можна визначити, яка саме умова не виконується на Pi. Тому додано read-only `GET /api/alignment-status`. Він повертає одну причину:
- `RECORD_MISSING_OR_UNREADABLE`
- `RECORD_NOT_ROOT_PROTECTED`
- `RECORD_INVALID`
- `RECORD_FACTS_NOT_VERIFIED`
- `RECORD_BOOT_MISMATCH`
- `ASSET_HASH_MISMATCH_<file>`
- `VERIFIED`

Логіка рішення не змінена: `alignment_record()` = `alignment_status()[0]`.

Решта умов preview після вирівнювання:
- `static_upload`: TX вимкнено, `sent=0`;
- свіжа поза (до 0,2 с);
- свіжі перечитані HOME і origin;
- HOLD і фактична зупинка.

## 4. Штатний обмежений допуск вирівнювання
Шаблон — `alignment-verified.first-run.template.json`. Хеші відповідають відновленій базі. Записує root після окремого дозволу, перед кожним boot заново.

Ключові умови:
- `camera_mount_verified` і `mapped_markers_verified` ставляться true лише після явного схвалення оператором залишку 85,7 мм (84,8 мм у площині) і статичного зміщення −5,06 / −7,70 см. Ці значення записуються в `scope`.
- `scope` обмежує допуск функціональним проїздом: ID23, 0–0,50 м. Він не є прийманням ±10 см.
- `nav_mission.vesc_physically_isolated=true` правдивий лише для ізольованої фази завантаження.
- `datum_to_ekf_ned` береться з FRONT-DATUM-MEASUREMENTS.

Захисти не обходяться: файл лише фіксує вже встановлені факти, а всі наявні перевірки лишаються. Звуження допуску за `scope` у коді не реалізовано, його контролює каталог `confirmed_sections`.

## 5. Інтеграція admit_execution (`--mission-admission-marker /run/ugv-first-run/admission`)
`mission_admission()` у `hold_runner.py` спрацьовує в tick Owner (без незавершеного DISARM), коли виконано все разом:
- місія `VERIFIED`;
- root-маркер у root-каталозі містить рівно `FIRST-RUN <boot_id> <request_id перевіреної місії>`;
- атомарний claim `mission-admission-<request_id>` (O_EXCL+fsync).

Тоді один раз викликається наявний `MissionOwner.admit_execution()`. Відмова фінальна, повтору немає. Статус — `GET /api/mission-admission`. Через IPC/HMI допуск не відкривається.

Обмеження: допуск дозволено лише в профілі місії, операторські профілі його відхиляють. Тест на справжньому `MissionOwner` підтверджує, що за невиконаних умов `admit_execution` відмовляє, і стан місії не змінюється.

## Блокери поза цим патчем (рішення разом з Codex)
1. **Фази в одному процесі.**
   - Причина: профіль місії вимагає `--brake-hold-only`, `safety_ready` вимагає hold_only для upload, а `traction_readiness()` при hold_only завжди дає `BRAKE_HOLD_ONLY`. Перезапуск Owner переводить місію у FAILED.
   - Наслідок: admission у поточній архітектурі завжди REFUSED, і це правильна поведінка.
   - Потрібне рішення: керований перехід BrakeLink hold_only→functional у тій самій сесії після VERIFIED, або read-only перевірка вже завантаженої місії в новому процесі.
2. **ExternalNav в AUTO.**
   - Причина: `static_writer` (`--nav-mission-tx`) шле лише в HOLD/DISARMED з inhibit і STOP latch. В ARMED/AUTO він назавжди відкликає TX, а `_execution_safe()` вимагає живого TX.
   - Потрібне рішення: окремий операційний writer для ARMED+AUTO, з відкликанням за втратою пози, без умови `vesc_physically_isolated`.
3. **Апаратні умови.**
   - Native interlock: `enforces_elrs_stop_latch()` не підтверджено, `interlock_io` не передається в службу.
   - Незалежний зворотний сигнал гальм (`traction_ready`).
   - Фактичний гальмівний пробіг.
   - Межа 0,10 м/с.

## Процедура інтеграції (кожен крок — окремий дозвіл)
1. На Pi, без служб, із перевіреної копії GitHub і цього пакета: `bash stage.sh "$base" "$repo/DAY 27/mvp-ekf3-xy/combined" "$(mktemp -d /tmp/ugv-first-run.XXXXXX)"`.
2. Тести на staging:
   - `PYTHONPATH="$stage/owner:$stage/optical:$stage" python -m unittest -v test_first_run` (39 OK);
   - комбіновані `test_combined.py` (9 OK).
3. Ізольований HOLD/DISARMED, тяга фізично від'єднана. Перевірений drop-in профілю origin/SRC2 + `--local-ekf-bench-action home --local-position-interval-us 100000`. Очікування:
   - `local_ekf_setup=HOME_CONFIRMED`;
   - `local_position_rate.request=ACK_ACCEPTED`, `autopilot_rate_hz≈10`;
   - EKF_STATUS_REPORT не старіший за 0,5 с.
   Повернути вихідний drop-in.
4. Після схвалення залишку оператором root записує alignment-запис для поточного boot. Перевірити `GET /api/alignment-status` = `VERIFIED`.
5. Профіль місії з `--dynamic-mission-profile … --nav-mission-tx --local-position-interval-us 100000 --mission-admission-marker /run/ugv-first-run/admission`. Далі:
   - PREVIEW `{"start":"home","target_type":"distance","distance_from":"home","distance_m":0.5}`;
   - REQUEST → `VERIFIED`, повний readback;
   - root-маркер `FIRST-RUN <boot> <request_id>`;
   - очікувано `/api/mission-admission` = `REFUSED` (блокер 1) — це стендовий доказ, що gate не обходиться.
6. ARM/AUTO/рух — лише після закриття блокерів 1–3 та окремого допуску.

Rollback: повернути перевірений drop-in, видалити маркери `/run/ugv-first-run/admission` і alignment-запис; інтервал повернути через `--local-position-interval-us 0` або reboot FC. HOME відновлюється лише окремою дією з тим самим readback.

## Офлайн-результати
| Набір | Результат |
|---|---|
| `test_first_run.py` (HOME, інтервал, парсер, admission, alignment) | 39 OK |
| Той самий набір на базі без патча | 33 errors (негативний контроль) |
| `combined/test_combined.py` 984e11d на базі з патчем | 9 OK (і 9 OK без патча) |

Хост — Windows. POSIX-імпорти замінено заглушками в `run_windows_host.py`, тому фізичні затримки, реальний serial та прийом пакетів Pixhawk не перевірялися.
