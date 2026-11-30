# Перший автономний рух: 2 м, ≤0,1 м/с, без вантажу

**Чернетка.** Актуальний короткий сценарій без встановлення: `../FUTURE-AUTO-2M.md`. Патчі нижче базуються на `7b42f64` і **не** застосовувати поверх поточної роботи Codex (WEB-гальма) без rebase і окремого допуску. Оптичний тест 2 м їх не потребує (`../manual-2m/DYNAMIC-2M.md`).

Офлайн-кандидат. Нічого не встановлено на Pi чи Pixhawk. База: payload `day30-4e59f5a` + DAY 30 Lua того часу. Порядок накладання (лише staging після rebase): `../manual-2m/manual-roll.patch` → `ugv-brake-armed-only.patch` → `first-auto.patch`.

## Рівень допуску
`OPERATOR_SUPERVISED_NO_HARDWARE_INTERLOCK`. InterlockIO не імітується, поля native не заповнюються. Апаратне відключення тяги — лише E-STOP у руці помічника. Допуск складається з:
- root-grant `/run/ugv-first-run/motion-grant.json` на поточний boot, ≤30 хв, з п'ятьма підтвердженнями оператора (`motion-grant.template.json`);
- GPIO17, валідного ELRS, CH8 dead-man, нейтралі CH3;
- свіжого heartbeat;
- нерухомості: оптика ≤2,5 см за ≥0,6 с і EKF ≤0,02 м/с;
- командного readback SERVO5/6. Положення гальм не підтверджується.

## Що змінено
| Компонент | Зміна |
|---|---|
| `production_stop/first_run_motion.py` (новий) | `FirstRunAdmission` дає ResetConditions зі спостережуваних даних. `MissionBrakeLink` дозволяє одне відпускання на запуск Owner, лише в ARMED, через `UGVBRAKE03`. |
| `owner_bridge.py` | Якщо є `admission`: `traction_readiness` = STOP latch + `brake.readiness`; RESET STOP за умовами допуску. Шлях native не змінено. |
| `web_arm.py` | Якщо є `admission`: ARM дозволено при гальмах APPLY (`arm_blocker`). Шлях native не змінено. |
| `externalnav.py` | Окремий grant `nav_motion` (`profile=FIRST_RUN_MOTION_2M`, ≤30 хв). Ізольовані `nav_bench`/`nav_mission` не змінено. |
| `pixhawk_telemetry.py`, `diagnostics.py` | Новий лічильник `link_serial`. У профілі руху readback (параметри, RC, servo, LOCAL_POSITION) не стирається кожним heartbeat у ARMED, лише при втраті зв'язку. Без цього рух під Owner неможливий. |
| `hold_runner.py` | `--first-run-motion-grant` вимагає повний профіль і виключає всі стендові. Без маркера inhibit Owner не стартує: Web DISARM мусить працювати. Через IPC доступний лише BRAKE_APPLY. |
| `ugv_brake.lua` | `UGVB_ARMED_ONLY=1` (за замовчуванням 0, тоді поведінка не змінюється). RESET_RELEASE приймається лише в ARMED HOLD. Відпускання утримується лише в HOLD/AUTO. CH8 APPLY скасовує дозвіл без повторного відпускання. AUTO без відпускання → `set_mode(HOLD)`. |

## Порядок операцій (одна місія на запуск Owner)
1. Owner стартує без inhibit, STOP latched, гальма APPLY. CH8 у APPLY → `MISSION_READY`.
2. PREVIEW/REQUEST `FIRST_RUN_REQUEST` (home → 2,00 м) при живому TX `nav_motion` → `VERIFIED`, повний readback.
3. RESET STOP (HMI). Потрібні: DISARMED, HOLD, 999/999, нерухомість, CH8 APPLY.
4. Root-маркер `FIRST-RUN <boot> <request_id>` → одноразовий `admit_execution`.
5. ARM через HMI у HOLD. Гальма лишаються APPLY.
6. Протягом 20 с CH8 → RELEASE. Owner шле RESET_RELEASE. Після readback 2000/2000 і 1 с settle стан стає `traction_ready`.
7. AUTO через CH6 → `RUNNING`. Lua і Owner утримують KEEP.
8. Кінець місії → HOLD → негайно APPLY → нерухомість → DISARM. Наступна спроба можлива лише з новим запуском Owner.

## Матриця відмов
| Подія | Owner | Pixhawk/Lua незалежно |
|---|---|---|
| GPIO17 STOP, WEB APPLY, DISARM | STOP latch → HOLD (APPLY), місія HOLD | Немає дозволу → APPLY; AUTO → HOLD |
| CH8 → APPLY | `CH8_LEFT_RELEASE` → HOLD | Дозвіл скасовано → APPLY; AUTO → HOLD |
| Втрата ELRS / CH3 не в нейтралі | `BRAKE_RC_*` / `THROTTLE_NOT_NEUTRAL` | RC invalid → APPLY; AUTO → HOLD |
| Втрата Pi/Owner/serial | Lease не поновлюється | Через 350 мс APPLY; AUTO → HOLD |
| Втрата пози, ExternalNav або EKF | TX відкликається, місія HOLD, gate STOP → APPLY | AUTO без дозволу → HOLD |
| Зміна режиму, сплив grant | `MODE_NOT_HOLD_OR_AUTO` / `MOTION_GRANT_EXPIRED` | Режим не HOLD/AUTO → APPLY |
| AUTO до відпускання; 20 с без AUTO; немає readback 2000 за 1,5 с | Цикл завершено, APPLY | AUTO → HOLD |

Офлайн: `test_first_run_motion.py` 28 OK, Lua 3 набори OK. Регресія: DAY 30 `test_service_owner` 14/15 (один провал — права каталогу на Windows, такий самий на базі), DAY 29 `test_first_run` 36/39 (три помилки — немає приватного файлу калібрування в робочій копії).

## Незавершені компоненти до першої місії
1. **Секція 0–2 м.** Поточний scope alignment-запису — ID23, 0–0,5 м. Потрібен `SECTION_CANDIDATE` з ручного проходу (`../manual-2m`) і схвалення оператором.
2. **Alignment-запис з `nav_motion`.** Root на поточний boot: `profile`, `expires_monotonic` (≤30 хв), `ekf_origin_wgs84_msl` і `datum_to_ekf_ned`, ті самі, що в `nav_mission`.
3. **Lua.** Встановити `ugv-brake-armed-only` з `UGVB_SERVICE=0`, `UGVB_ARMED_ONLY=1`, `UGVB_CH_APPLY/RELEASE=999/2000`. Таблиця параметрів 10→11, тому потрібне перезавантаження FC. Перевірити `RC_OPTIONS` біт 2, `SERVO5/6_FUNCTION=94/95`.
4. **Pixhawk, лише читання й рішення оператора.** `FS_ACTION=0`, тому GCS failsafe не підтверджено. Перевірити RC failsafe (`FS_THR_ENABLE`), `WP_SPEED ≤0,1`, `0<WP_RADIUS<0,5`. Lua покриває втрату Pi та RC, але не замінює їх.
5. **ESC C/D.** Телеметрію VESC ще жодного разу не бачили наживо. Потрібна перевірка напрямку обертання обох коліс.
6. **Гальма.** Поведінка при знеструмленні (E-STOP) і фактичне гальмування з 0,1 м/с не перевірені. Фізичного зворотного сигналу немає.
7. **Узгодження з Codex.** `first-auto.patch` зроблено на встановленому payload. Поточні зміни Codex у `hold_runner`/`BrakeLink` (CH8+WEB, BENCH_OWNER_LOST) вимагатимуть rebase.

## Інтеграція (кожен крок — окремий дозвіл)
1. Staging-копія payload. `git apply --check`, потім `git apply` трьох патчів. Офлайн-тести на Pi: `PYTHONPATH="$stage/owner:$stage:$stage/optical" python3 -m unittest test_first_run_motion test_manual_roll`. Lua: `test_ugv_brake.lua`.
2. Ручний прохід 2 м (`../manual-2m/MANUAL-2M.md`) → схвалена секція 0–2 м.
3. Встановлення Lua + параметри + перезавантаження FC. Readback параметрів.
4. **Колеса в повітрі:** ровер на підставках, повний порядок операцій 1–8 з реальними C/D. Перевірити напрямок, KEEP, кожен рядок матриці відмов: CH8, STOP, вимкнення Owner, вимкнення пульта, закривання камери. Скрізь очікується APPLY і HOLD.
5. Root записує alignment-запис з `nav_motion` і motion-grant (`date +%s`, ≤30 хв). Маркер inhibit прибрати, Owner запустити з профілем:
   `--functional-brake-boot-id B --web-arm-boot-id B --externalnav-tx --observe-brake-pwm --navigation-readback --dynamic-mission-profile P --local-position-interval-us 100000 --mission-admission-marker /run/ugv-first-run/admission --first-run-motion-grant /run/ugv-first-run/motion-grant.json` + web-disarm/journal.
6. Наземний прохід 2 м за порядком операцій. Помічник з E-STOP, оператор з CH8.
7. Rollback: штатний `ugv-hmi` (observe-only, inhibit), `UGVB_ARMED_ONLY=0`, видалити `/run/ugv-first-run/*` і grant `nav_motion`.
