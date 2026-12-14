# ЗВІТ CURSOR №1 | DAY43 VESC COMMISSIONING

Дата: 14.12.2026.
Гілка: `feature/ugv-day43-vesc-commissioning`.
База: `backup/ugv-day42-20261213-final` = `d0c3222ee8f8c17dee199d6fc3038668d0cd8b60`.
Merge у `main` не виконувався. Force push не виконувався. Git config не змінювався.

Прочитано перед роботою:

- `DAY 42/DAY42-FINAL-REPORT.md`
- `DAY 42/DAY43-HANDOVER.md`
- `DAY 42/DAY43-VESC-COMMISSIONING-PLAN.md`
- `DAY 42/VESC-POWER-ON-PROCEDURE.md`

LIVE MOTION: BLOCKED.
Перший ручний прогін не допущений.
ARM, RELEASE, STOP RESET, рух, PARAM_SET, `--first-motion-traction`, safety bypass не виконувались.
Перевірки пульта і рух стіків у DISARMED не повторювались.
Загальні аудити, 5MIN USB і 35MIN HOLD не запускались.
Параметри VESC і Pixhawk не змінювались.
PWM не вважається duty VESC.
Виміри не вигадувались. Недоступне поле записане як НЕДОСТУПНО.

Приватні Windows-докази в Git не входять:
`C:\Users\user\Documents\UGV-Day43-secure-20261214\startup\day43-startup-vesc-snapshot.txt`
SHA256 `1d1d28d3bd8c3a2a408fe15585e55ac5d2e3fe9cf947078fbf62dee169f25694`.

## Підтвердження оператора на цьому boot

Оператор підтвердив подачу живлення DAY43:

- ровер був повністю знеструмлений
- живлення обох VESC C/D підключене
- обладнання ввімкнене
- платформа закріплена
- гальма затиснуті
- фізичний STOP досяжний
- оператор присутній
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі
- правий стік у нейтралі

Це заява оператора на новий boot. Старі допуски DAY42 не переносяться.
Агент живлення не подавав. SSH і програмний зріз не є доказом фізичного живлення VESC.

## Стан після ввімкнення

Один короткий read-only зріз. Команд керування не було.
Exclusive `SERVO_OUTPUT_RAW` не відкривався.
`sudo -n true` = FAIL: потрібен пароль. Обходу пароля немає. Живий підрахунок `UGVSTOPC1` через `strace` не знімався.

| Перевірка | Результат |
| --- | --- |
| SSH | PASS, `ugvs2@192.168.110.60`, BatchMode |
| Pi boot | `3a16863c-1c07-436b-8b0e-2325415dd751` |
| Kernel | `6.18.34+rpt-rpi-2712` |
| UTC | 2026-12-14T11:06:09Z |
| Uptime | 4294.24 s |
| Owner | PID 962, active/running, NRestarts 0 |
| Gateway / auth | 964 / 1448, active/running, NRestarts 0 |
| FC | HOLD mode 4 / DISARMED true, heartbeat 0.422 s, firmware 4.7.2 |
| STOP latch | true, `reset_available=false` |
| Trusted inhibit | YES |
| Movement | `movement_allowed=false`, `motion_permitted=false` |
| PWM гальм | 999/999 APPLY FRESH, `brake_release=HOLD` |
| ExternalNav TX | OFF, sent 0 |
| Sole serial owner | `/dev/ttyACM1` PID 962 |
| Production traction | `--first-motion-traction` відсутній, first-motion dir відсутній |
| Persist cutoff | `STOP_CUTOFF_INSTALLED`, `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0` |
| Readiness | `CUTOFF_INSTALLED_READY`, `live_motion=BLOCKED` |
| `/run` маркери | відсутні і не є persist proof |
| Автостарт тяги | немає: `drive_control_activated=false`, `--brake-hold-only`, HOLD/DISARMED |
| RC телеметрія без руху стіків | CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5=999, CH6=999, CH7=999, CH8=999 |

Новий boot не збігається з DAY42 boot `b1efeac9-4748-4679-8426-54d46ab4f252`.
Owner cmdline містить `--functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751`.
STATUSTEXT містить свіжий `UGVB_HOLD_RX APPLY_ONLY`. Це стан гальмівного Lua, не телеметрія VESC.

Захисти після ввімкнення збережені. Автоматичного ARM, RELEASE, STOP RESET і руху не спостерігалось.

## VESC C

Фізичне живлення: заява оператора, що живлення VESC C підключене і обладнання ввімкнене.
Наявний програмний інтерфейс: відсутній.
Окремої відповіді VESC C на USB, CAN, UART, HTTP Owner і VESC Tool немає.
Доступність VESC C через наявний live-інтерфейс: НЕДОСТУПНО.

## VESC D

Фізичне живлення: заява оператора, що живлення VESC D підключене і обладнання ввімкнене.
Наявний програмний інтерфейс: відсутній.
Окремої відповіді VESC D на USB, CAN, UART, HTTP Owner і VESC Tool немає.
Доступність VESC D через наявний live-інтерфейс: НЕДОСТУПНО.

Pi не розрізняє C і D: окремого шляху до жодного з двох VESC немає.

## Наявні інтерфейси

| Шлях | Результат 14.12.2026 11:06:09Z |
| --- | --- |
| USB Pi | лише hub, MyMedia MyUSB Drive, Holybro Pixhawk6C |
| Serial Pi | `/dev/ttyACM0`, `/dev/ttyACM1` — Pixhawk. `/dev/ttyAMA10` — бортовий UART без власника, не VESC |
| CAN | інтерфейсів немає |
| HTTP `/api/state` | немає duty, VESC, RPM, струму, напруги, MOSFET, fault code VESC |
| HTTP `/api/owner-diagnostics` | немає телеметрії VESC. `sys_status` лише `age_s/at/enabled/health/present` |
| HTTP `/api/production-stop` | немає телеметрії VESC |
| HTTP `/api/externalnav` | немає телеметрії VESC |
| VESC Tool на Pi | відсутній |
| Python `vesc` / `pyvesc` | відсутні |
| Процеси VESC | відсутні |
| Windows COM | портів немає, `SERIALCOMM` відсутній |
| Windows USB | hub, HID/input, без VESC/STM/USB-Serial |
| VESC Tool на Windows | файли є: `Desktop\vesc_tool_7.00.exe`, `Downloads\vesc_tool_6.02.exe`. Процес не запущений |
| Наявне з'єднання для VESC Tool | немає |

`fault` у HTTP є службовим полем Owner/ExternalNav/brake, не fault code VESC.
Pixhawk `SYS_STATUS` не є телеметрією VESC.
Нова шина, новий датчик і нове обладнання не додавались.

## Напруга

VESC C input voltage: НЕДОСТУПНО.
VESC D input voltage: НЕДОСТУПНО.

## Duty

VESC C duty: НЕДОСТУПНО.
VESC D duty: НЕДОСТУПНО.
Статус: `DUTY_NOT_OBSERVED`.
PWM 999/999 гальм і RC PWM не є duty VESC.
Exclusive PWM тяги не відкривався.

## RPM

VESC C RPM: НЕДОСТУПНО.
VESC D RPM: НЕДОСТУПНО.

## Motor current

VESC C motor current: НЕДОСТУПНО.
VESC D motor current: НЕДОСТУПНО.

## Battery current

VESC C battery current: НЕДОСТУПНО.
VESC D battery current: НЕДОСТУПНО.

## Fault codes

VESC C fault codes: НЕДОСТУПНО.
VESC D fault codes: НЕДОСТУПНО.

## MOSFET temperature

VESC C MOSFET temperature: НЕДОСТУПНО.
VESC D MOSFET temperature: НЕДОСТУПНО.

## Налаштовані обмеження

Фактична конфігурація лімітів VESC C: НЕДОСТУПНО.
Фактична конфігурація лімітів VESC D: НЕДОСТУПНО.
Читання `l_max_duty`, `l_min_duty`, струмових лімітів і timeout VESC не виконане: наявного шляху читання немає.
Параметри VESC не змінювались.

Програмний ліміт команди в установленому `cutoff.py`: `DUTY_LIMIT = 0.02`.
Це не вимір VESC і не підтвердження фактичного ліміту контролера.
`MOT_THR_MAX` не читався повторно і не є лімітом duty VESC.

## Нейтральний стан приводів

Фактичні докази без команди руху:

- оператор підтвердив нейтраль лівого стіка і правого стіка
- оператор підтвердив SA/SB/SC/SD вгору
- оператор підтвердив закріплену платформу і затиснуті гальма
- RC телеметрія на зрізі: CH1=1500, CH2=1500, CH3=1495, CH4=1500, CH5–CH8=999
- HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999 збережені
- `movement_allowed=false`, `drive_control_activated=false`
- auto-resume немає

Duty VESC C у нейтралі: НЕДОСТУПНО.
Duty VESC D у нейтралі: НЕДОСТУПНО.
Наявний PWM гальм 999/999 є командою APPLY, не нейтральним duty VESC.
Нейтральний duty VESC не підтверджений виміром.

Окремого нового підтвердження, що колеса не зрушили після подачі живлення, у цій заяві оператора немає. Фізичну нерухомість коліс після ввімкнення треба підтвердити окремо, без руху стіків.

## Метод підтвердження фактичного duty ±0.02

Підтвердити фактичний duty ±0.02 можна лише наявним читанням VESC, без запуску моторів для створення виміру:

1. Має існувати вже підключений шлях: USB, UART або CAN до VESC C і VESC D, або VESC Tool через уже наявне з'єднання.
2. Read-only зняти живу телеметрію duty кожного VESC при нульовій команді.
3. Read-only прочитати конфігурацію лімітів VESC, без запису параметрів.
4. Порівняти фактичний duty і фактичний ліміт з ±0.02.
5. PWM, `MOT_THR_MAX` і програмний `DUTY_LIMIT = 0.02` цим підтвердженням не є.

Зараз крок 1 не виконаний: наявного шляху немає. Метод визначений. Вимір не виконаний. Статус: `DUTY_NOT_OBSERVED`.

## VESC Tool

На Pi VESC Tool відсутній.
На Windows є виконувані файли VESC Tool 7.00 і 6.02.
Наявного COM/USB/CAN з'єднання з VESC зараз немає.
VESC Tool через наявне з'єднання зараз використати не можна.
Нове обладнання і новий кабель не додавались.
VESC Tool не запускався і команд мотора не надсилав.

## Стан захистів

- HOLD / DISARMED збережені
- STOP latch активний, `reset_available=false`
- trusted inhibit YES
- гальма APPLY 999/999, `brake_release=HOLD`
- persist cutoff валідний, `traction=BLOCKED`, `motion=BLOCKED`, `auto_resume=0`
- ExternalNav TX OFF, sent 0
- `--first-motion-traction` вимкнений
- `physical_drive_interlocked=false`
- `native_elrs_interlock=UNVERIFIED`
- `BRAKE_POSITION_SENSOR_ABSENT` / mechanical brake state `UNCONFIRMED` з боку датчика; фізичний затиск підтвердив оператор
- LIVE MOTION BLOCKED

Живий підрахунок кадрів `UGVSTOPC1` на цьому зрізі не знятий через `sudo -n` FAIL. Persist запис містить `cutoff_live_tx=1`. Це не підміна live-лічильника.

## Залишкові блокери

- Немає наявного live-шляху телеметрії VESC C і VESC D.
- Напруга, duty, RPM, motor current, battery current, fault codes, MOSFET temperature: НЕДОСТУПНО.
- Фактичні ліміти VESC не прочитані.
- Фактичний duty ±0.02 не підтверджений.
- Нейтральний duty VESC не виміряний.
- VESC Tool без наявного з'єднання не використовується.
- `DUTY_NOT_OBSERVED`.
- `sudo -n` на цьому boot вимагає пароль; live `UGVSTOPC1` count не знятий.
- Production traction не є live motion path.
- Drive acceptance і перший рух не відкривались.
- `native_elrs_interlock=UNVERIFIED`.
- `physical_drive_interlocked=false`.
- ARM, RELEASE, STOP RESET, рух лишаються забороненими.

## Наступна конкретна практична дія

Наступний безпечний крок без руху і без нового обладнання:

1. Оператор підтверджує фізичну нерухомість коліс після ввімкнення, збереження затиску обох гальм, досяжність фізичного STOP, присутність, SA/SB/SC/SD вгору, лівий стік у нейтралі, правий стік у нейтралі.
2. Оператор повідомляє, чи вже існує фізичне з'єднання USB, UART або CAN від VESC C і/або VESC D до Raspberry Pi або Windows. Новий кабель і нове обладнання не додаються.
3. Якщо наявного з'єднання немає — телеметрія лишається НЕДОСТУПНО, motor acceptance не відкривається.
4. Якщо наявне з'єднання є — окремий допуск на read-only VESC Tool або наявний інтерфейс: напруга, duty, RPM, струми, faults, MOSFET temperature, читання лімітів без запису і без команд мотора.
5. Лише після фактичного duty і окремого допуску готувати motor acceptance і active traction cutoff: платформа закріплена, гальма затиснуті, STOP досяжний, лише вперед/назад, реверс після повної зупинки, duty в межах ±0.02 за виміром, STOP термінальний, без auto-resume.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

LIVE MOTION: BLOCKED.
DUTY_NOT_OBSERVED.
