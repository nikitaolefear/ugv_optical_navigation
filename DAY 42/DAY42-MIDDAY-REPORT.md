# DAY42 — ОБІДНІЙ ЗВІТ

Дата: 13.12.2026.
Гілка: `feature/ugv-day42-rc-practical-configuration`.
Базовий SHA до цього збереження: `8f3c2dea325fcc82ddf041df40577ee92abcb07d`.
Поточна операція завершена без нових live-дій. Raspberry Pi не вимикався.

Нові тести, `35MIN HOLD`, `PARAM_SET`, ARM, RELEASE, STOP RESET, рух і safety bypass не виконувались.
Приватні Windows-логи в Git не входять.

## Старт і відновлення HOLD

Джерело: `DAY 42/STARTUP-READINESS.md`, `DAY 42/HOLD-RESTORATION-AND-ACCEPTANCE.md`.

- Новий boot `a4172e74-6f6b-43ab-b707-b104b6d91696`.
- Стартовий зріз: MANUAL/DISARMED, захисти активні. STARTUP PREFLIGHT для HOLD readiness тоді був FAIL.
- Exclusive readback APPLY_ONLY=1.0 і SERVICE=0.0: PASS.
- Один SET_MODE HOLD о 11:33:17 UTC підтверджено HOLD/DISARMED. Перший post-restore guard завершився FAIL і лишається FAIL.
- Restore-only 60 s: `RESTORE_ONLY_60S_PASS`.
- Після карти пульта SB/CH6 знову HOLD/DISARMED. `SET_MODE` у практичній ELRS-перевірці не надсилався.

## 5MIN USB

`DAY 42/HOLD-RESTORATION-AND-ACCEPTANCE.md`: 5MIN USB/Pixhawk PASS.

- Вікно 11:37:42 UTC, Owner тоді 20185, boot той самий.
- 301.511 s, 206/206, exit 0.
- USB events, reset і reboot не виявлені.
- `35MIN HOLD` не запускався.

## Змінені параметри Pixhawk

Джерело: `DAY 42/RC-PARAM-WRITE.md`. PARAM_SET PASS для допущеного набору.

| Parameter | Було | Стало |
| --- | --- | --- |
| `MODE1` | 0 | 4 |
| `MODE6` | 10 | 4 |
| `INITIAL_MODE` | 0 | 4 |
| `FS_ACTION` | 0 | 2 |
| `MOT_THR_MIN` | 6 | 0 |
| `MOT_THR_MAX` | 100 | 5 |
| `MODE2` | 4 | 4, без запису |

`MOT_THR_MAX=5` — це 5 % у native MANUAL після ARM. Це не підтверджений ліміт duty VESC ±0.02.
Rover 4.7.2 не приймає `MOT_THR_MAX=2` як робочу стелю.

## Карта пульта SA/SB/SC/SD і стіки

Джерело: `DAY 42/TX-CONTROL-MAP.md`. Карта PASS.

| Назва | Канал | Функція | Безпечне положення |
| --- | --- | --- | --- |
| SA | CH5 | ARM/DISARM, `RC5_OPTION=153` | вгору, CH5=999 |
| SB | CH6 | режими, `MODE_CH=6` | вгору, CH6=999, HOLD |
| SC | CH7 | окремої aux-функції немає | вгору, CH7=999 |
| SD | CH8 | окремої aux-функції немає | вгору, CH8=999 |
| Лівий стік | CH3 / CH4 | газ / рискання | нейтраль |
| Правий стік | CH1 / CH2 | кермо / тангаж | нейтраль |

SA вниз — сторона ARM. Під час DISARM SA лишати вгору.
Усі три положення SB після `MODE1=4` і `MODE6=4` лишають Hold.

## ELRS connection

`DAY 42/ELRS-CONNECTION-CHECK.md`: після підтвердження RF Owner показав RC present/enabled/health=true.
Спостережено HOLD → MANUAL через карту режимів, не через SET_MODE Owner.
Початковий стан без валідних каналів лишається окремим записом.

Практична перевірка після карти: `DAY 42/ELRS-PRACTICAL-CONTROL-CHECK.md`.

- SB/CH6 → HOLD/DISARMED: PASS
- Телеметрія лівого стіка / CH3: PASS
- Втрата / відновлення ELRS: PASS
- Автоповернення в MANUAL і ARM після відновлення лінку не було

ELRS connection: PASS для поточного healthy RC на цьому boot.
RC MANUAL readiness лишається BLOCKED.

## RC failsafe

`FS_ACTION=2` записаний. Практично підтверджено: втрата RC health не зняла HOLD і не виконала ARM.
Під час обриву PWM лишався 999/999. Після відновлення HOLD/DISARMED зберігся.
`FS_OPTIONS=0` у Hold режим не змінює.

RC failsafe: PASS у межах DISARMED/HOLD. Це не доказ відсікання активної тяги після ARM.

## Production traction integration

Офлайн-пакети на GitHub, live install не виконувався:

| Гілка | SHA | Стан |
| --- | --- | --- |
| `feature/ugv-day42-first-motion-completion` | `287013399e0c12130be8ea161fa63f791f87d2a1` | Офлайн first-motion пакет. Live install не допущений. |
| `feature/ugv-day42-existing-hardware-commissioning` | `7c62f2f8b279c7f67ce135e1e97ad8fda2b2536d` | `TRACTION.lock`, traction flag off. Live install не виконувався. |
| `feature/ugv-day42-practical-architecture` | `bb627f390c45446b3e7b0eb9893d94c46ac47da2` | Архітектурне рішення. Рух не допущений. |
| `feature/ugv-day42-native-manual-commissioning` | `20fe2e01b1ae6c4a20826dd7a675a5c9cfbcd9cd` | Cloud preflight без live RC. RC MANUAL BLOCKED. |

Production traction на живому Owner: не встановлена, не прийнята, WIP.
`--first-motion-traction` вимкнений. Mission Lua не розгорнута.
`physical_drive_interlocked=false`. `native_elrs_interlock=UNVERIFIED`.

Незавершеної окремої реалізації emergency traction-cutoff у робочих деревах DAY42 не знайдено.
Незакомічених DAY42 файлів у `day42-rc-practical-configuration`, `day42-startup` і `day42-first-motion-completion` немає.

## Поточний стан STOP

- STOP latched.
- GPIO17 — передній бампер. Шлях Pi → Owner → команда гальма APPLY.
- PWM 999/999 — команда, не фізичний доказ затиску.
- Brake Lua не перехоплює native MANUAL throttle.
- Пряме апаратне відсікання тяги C/D не підтверджене.
- Перевірка незалежного STOP як відсікання команд тяги: NOT RUN, оператор не допустив.
- Непідтверджений шлях відсікання тяги: BLOCKER, WIP, не прийнятий компонент.

STOP як програмний latch і команда APPLY зараз активні. STOP як незалежне відсікання тяги не прийнятий.

## Незавершені задачі — WIP, не прийняті

- Незалежний STOP / emergency traction-cutoff: WIP, BLOCKER, NOT RUN.
- Production traction live integration: WIP, не встановлена, не прийнята.
- `native_elrs_interlock`: UNVERIFIED.
- Фізична ізоляція тяги в Owner: `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED`.
- `BRAKE_POSITION_SENSOR_ABSENT`.
- Повний Lua executable inventory: UNPROVABLE без зняття SD.
- `35MIN HOLD`: не запускався.
- ARM, RELEASE, рух, перший проїзд: не відкривались.
- Live install first-motion / commissioning: не виконувався.

Жоден із цих пунктів не отримує PASS у цьому збереженні.

## Read-only snapshot перед обідом

Один короткий зріз о 13:16:14 UTC. Команд керування не було.
Приватний файл: `C:\Users\user\Documents\UGV-Day42-secure-20261213\midday\midday-readonly-snapshot.txt`
SHA256 `bfa0cf59f66b9179b2e95d8324f4ce9e6aa30f5faa129f015a893369aeffac28`.

| Перевірка | Результат |
| --- | --- |
| Boot | `a4172e74-6f6b-43ab-b707-b104b6d91696` |
| FC | HOLD / DISARMED, heartbeat 0.883 s, firmware 4.7.2 |
| STOP | latched, `reset_available=false` |
| Trusted inhibit | YES, `/run/ugv-disarm-policy/inhibit` |
| Movement | `movement_allowed=false` |
| PWM | 999/999, `brake_command=APPLY`, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Owner | PID 79462, NRestarts 0, active/running |
| Gateway / auth | 964 / 1678, active/running |
| RC | healthy, CH1=1500, CH2=1500, CH3=1504, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |
| Interlock | `physical_drive_interlocked=false`, `native_elrs_interlock=UNVERIFIED` |
| Missions / recorder / exclusive | ключів mission/record/session у `/api/state` немає; процесів recorder/exclusive не знайдено |
| Sole serial owner | свіжий `fuser /dev/ttyACM1` без sudo: лише PID 79462 `python`. Інших власників немає |

Після збереження оператор підтвердив: ровер фізично нерухомий, обидва гальма затиснуті, тяга C/D ізольована. Raspberry Pi не вимикався. Штатне вимкнення можна готувати.

## GitHub на момент збору

Усі сьогоднішні feature-гілки DAY42 уже були на GitHub до цього коміту:

- `feature/ugv-day42-startup` `d704f94c9b2607e8f238ebcfd45359d420312761`
- `feature/ugv-day42-hold-acceptance` `844831b7b87dc059e921367eabab2935bc55ec7d`
- `feature/ugv-day42-elrs-connection-check` `d0e58f5b2ff6ecdfc178db81be97e268e79bd227`
- `feature/ugv-day42-rc-practical-configuration` `8f3c2dea325fcc82ddf041df40577ee92abcb07d`
- `feature/ugv-day42-first-motion-completion` `287013399e0c12130be8ea161fa63f791f87d2a1`
- `feature/ugv-day42-existing-hardware-commissioning` `7c62f2f8b279c7f67ce135e1e97ad8fda2b2536d`
- `feature/ugv-day42-practical-architecture` `bb627f390c45446b3e7b0eb9893d94c46ac47da2`
- `feature/ugv-day42-native-manual-commissioning` `20fe2e01b1ae6c4a20826dd7a675a5c9cfbcd9cd`

Backup: `backup/ugv-day42-20261213-midday`.
`main` не змінювався. Гілки й worktree не видалялись.

## Наступний практичний крок після обіду

Після свіжого підтвердження фізичної нерухомості, затиску обох гальм і ізоляції тяги C/D:

1. Лишати HOLD/DISARMED, STOP latched, SA вгору, SB вгору, стіки в нейтралі.
2. Не відкривати ARM, RELEASE, STOP RESET і рух.
3. Окремо допустити перевірку незалежного STOP як відсікання команд тяги, а не лише APPLY гальма.
4. Поки цей шлях не підтверджений, тяга C/D лишається фізично ізольованою.

Точний наступний крок: окремий допуск і перевірка STOP traction-cutoff. Без цього кроку практична перевірка приводів не починається.

## Підсумок збереження

Поточна RC-практична робота збережена в цій гілці.
Незавершений STOP traction-cutoff позначений WIP.
Pi лишається увімкненим.
Збереження виконано. Оператор підтвердив фізичну безпеку. Pi лишається увімкненим до штатного вимкнення.

LIVE MOTION: BLOCKED.
