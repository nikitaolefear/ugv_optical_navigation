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
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\read-can-mavlink.txt`
SHA256 `92e8ba044c276428818f2b884778f8ebae64b3a048292f21b54d07b8fa254095`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\retry-missing-can-params.txt`
SHA256 `25d79fbe935da177e5a893b9e969e57a4a49521c5467522e72007aed9f840819`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\observe-can1-nodes.txt`
SHA256 `e836ac5831829212404325190d1039ddcd390ef11a43d278c5863c423b08d62e`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\discover-node-ids.txt`
SHA256 `11e3e6200cc01a18bab10bc6d8d7e056356bcbbb07199bc8f2335bb9bcfdcc72`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\read-serial-for-slcan.txt`
SHA256 `421e21c8a2e4e90a6d58c57147409f6cf0917a739b2302d06050a0e84b50a492`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\request-uavcan-node-stream.txt`
SHA256 `7d583157e7ff3e3346ceb7338c18686768a68c4a9cb4101a5f29ffee57fc8a37`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\decode-can-frames.txt`
SHA256 `0787fa568208a29af5fdd4f7d33a0af8166397d25e91a17957bdb65bcff63cb8`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\confirm-serial-decode-can.txt`
SHA256 `9b3a1377e8b71ed26139e5a93691f48be0f9fa46f4dbecb7bebf761d42b81fbc`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\investigate-second-vesc-node.txt`
SHA256 `c6dd4fe4843173c6678c3e4c4e0a49d085e125a0c1cfae0da69a1eb76d993864`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\check-serial-holders-nosudo.txt`
SHA256 `4a56b28a31c655c268ad309fdc6875cc476f75bcb35b6fadbb9079809d04e941`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\can-check-after-id-change.txt`
SHA256 `57ae19ef5de985e3dcead5405e13c8d95ea572cbe9cf9718d88bae46df332c48`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\protect-now-after-id-check.txt`
SHA256 `5599a5c634afa1dddcfe69b381b3698c02714045e3fb877b14eda644cdb7ac05`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\inspect-live-owner-hmi.txt`
SHA256 `f6c9d61f31a12b39ea458aea7175faea3e63baf44dc66790825335870c1a3bef`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\read-live-hmi-paths.txt`
SHA256 `166bbb25508e4492197bc645e7e3230bcc2d3c1dd7b6ead8ecb25739ba6f9f15`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\protect-now-drive-setup.txt`
SHA256 `c154e8d0b931a7e55a566ab0c056603cf8b4c8d8a08776ab0cc97360b7216853`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\preinstall-snapshot.txt`
SHA256 `9fb4d1e78b5fceec052effab2e9b06e4b6701227ef8277d5bfe694ce2d171383`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\sudo-usb-now.txt`
SHA256 `eb6d9cc238142f6666610d6ee5174e436ceefeca46b6127eafd96841efc99f97`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\hash-live-hmi-targets.txt`
SHA256 `b426dc10fdb0a18ee7431e86027595152d80563c9128b8edc146c39d474ae3b4`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\live-install-rtdata.txt`
SHA256 `42b70547517fe891633c95fb43c809c2f878851b0d7b8dcea21399eb43bdb1b7`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\verify-live-hmi-rtdata.txt`
SHA256 `17245263c0e7e9019829a8c8c0d753485e7f2d9f5b1745ec916d66c03b7da71f`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\inspect-hmi-static-body.txt`
SHA256 `13da916ad6600468dc1d29f8226c9ed8355a4ba5207d4839433bba43ddec9e27`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\render-installed-hmi-template.txt`
SHA256 `1e2ab66728bbd24b6d819338fe33b8bed6021ccef9d7b79e42bcabdc355ecd79`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\vesc-conf-serialize-sizes.txt`
SHA256 `268ca722f4a8e38186bdec656de79fb4608f7d03c97525488a0a2566bef8228f`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\can-config-possibility.txt`
SHA256 `89a75cad341c6e75ba695d5fab603b855646630c13151fba2f152238d730fb5c`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\protect-now-conf-read.txt`
SHA256 `4483598bad713d9928ab6ee6ea596a4e04fc0b1869725f59465f6367e8f99f7d`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\vesc-conf-read-exec.txt`
SHA256 `de63b48bc52e22b4debf4f762c6a1564a31c8848379c6ae1fb64b0cbc6080731`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\vesc-conf-read-retry.txt`
SHA256 `2f1e43d3ac71988a913b71f6573b3f381a356777aa9066b3d0700e82605f67d3`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\protect-after-conf-read.txt`
SHA256 `a974b2ff39484595e645db859f2bd5ee63c18a3c3dfd0b8fb99a46179aa71def`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\prep-first-start-snapshot.txt`
SHA256 `4c8dbbea56aed4323d956b30642b9e3cff434c2989111efc783e9ec8418d8a06`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\prep-first-start-hmi-cutoff.txt`
SHA256 `b1685f8cc520cc7271a632ada66fd3ebe986fa0d360d35b5c8db22e02794b534`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\confirm-stage-command-path.txt`
SHA256 `f1eafc636f7692e03f2ad26fd04b9d1931e45467bd9e12e0bb780981490e4a97`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\pre-first-motion-enable.txt`
SHA256 `b422d66144c6d05c06d0aee27b39b8081d6829ca2abbba3bab8c6c498f9533f8`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\inspect-live-production-stop.txt`
SHA256 `2e6ab643cf54a2e70c533bef8b3399b8fe03bf16be1b99871773c526276315ba`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\enable-first-motion-path.txt`
SHA256 `f01a33e5d583edb040ee5ebebe74b04b6c30aa30e9813777da75869f3e2f8b32`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\verify-first-motion-attach.txt`
SHA256 `3b90c4d7ff3721799b1afabd2a8a38556841e842db4220b1431e5b70b196456e`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\pre-lua-consumer-install.txt`
SHA256 `1c699d2af059299f1f838a22854b2e08bee14613dc2d612f6d5faf4b3ba6f5a9`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\post-lua-consumer-block.txt`
SHA256 `83d8383949bd103bb2bd9b918f11e2ce9cedf4682e41a7ad63498be2f74c14df`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\prep-lua-consumer-hashes.txt`
SHA256 `4991951b186f77bae2d45357867864d1c3040302a765df687738cfd8f37f3ac6`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\prep-lua-attested-hash.txt`
SHA256 `b0e708cc3b414216230ab0a7f57a193c21c68f792109b242bdf3084ec8697c7d`.
`C:\Users\user\Documents\UGV-Day43-secure-20261214\drive\prep-lua-pi-backup.txt`
SHA256 `00e399f9b52484784c57fa41d3ac4e579772fc8574ac89eb249516515af6104b`.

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

Пізніше на тому самому boot оператор заявив: існує наявне фізичне CAN-з'єднання від VESC до Pixhawk 6C.
Це заява оператора про проводку. Вона не є виміром телеметрії і не ідентифікує окремо VESC C та VESC D.

Після CAN-зрізу оператор підтвердив фізичний стан і топологію:

- колеса нерухомі
- гальма затиснуті
- фізичний STOP досяжний
- оператор присутній
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі
- правий стік у нейтралі
- обидва VESC сидять на Pixhawk CAN1
- тотожність C/D зараз назвати не можна

Через CAN1 зміна `CAN_P2_DRIVER` не є наступним кроком. `PARAM_SET` не виконувався.

Пізніше оператор заявив: обидва VESC уже в режимі CAN/UAVCAN, але node ID і ESC index зараз невідомі.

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

## CAN і MAVLink після заяви оператора

Повторний live зріз: boot лишився `3a16863c-1c07-436b-8b0e-2325415dd751`.
UTC читання параметрів: 2026-12-14T11:10:17Z–11:11:33Z.
Owner PID 962 не зупинявся. Exclusive serial на `/dev/ttyACM1` не відкривався.
`sudo -n` лишався FAIL. Для цього читання `sudo -v` не знадобився: `/dev/ttyACM0` вільний і несе MAVLink2.
На `/dev/ttyACM0` виконано лише `PARAM_REQUEST_READ` і спостереження потоку. `PARAM_SET` не було.
Після читання: HOLD mode 4 / DISARMED, STOP latch, inhibit YES, APPLY 999/999, ExternalNav TX OFF, `movement_allowed=false`.

На Raspberry Pi як і раніше немає власного CAN-інтерфейсу.
Шлях телеметрії: VESC → CAN Pixhawk → MAVLink USB → Pi `/dev/ttyACM0`.
HTTP Owner як і раніше не публікує ESC/VESC поля.

### Поточні CAN-параметри

| Параметр | Значення | Зміст у Rover 4.7.2 |
| --- | --- | --- |
| `CAN_P1_DRIVER` | 1 | First driver. Фізичний CAN1 увімкнений на драйвер 1. |
| `CAN_P2_DRIVER` | 0 | Disabled. Фізичний CAN2 вимкнений. |
| `CAN_D1_PROTOCOL` | 1 | DroneCAN на драйвері 1. |
| `CAN_D2_PROTOCOL` | 1 | DroneCAN на драйвері 2. Драйвер 2 зараз не прив'язаний до фізичного порту, бо `CAN_P2_DRIVER=0`. |

Суміжні read-only значення:

- `CAN_P1_BITRATE=1000000`, `CAN_P2_BITRATE=1000000`
- `CAN_D1_UC_NODE=10`
- `CAN_D1_UC_ESC_BM=15`, `CAN_D1_UC_ESC_RV=15`, `CAN_D1_UC_ESC_OF=0`
- `CAN_D1_UC_OPTION=0`, `CAN_D1_UC_SRV_BM=0`, `CAN_D1_UC_SRV_RT=50`
- `CAN_D1_UC_POOL=16384`
- `CAN_SLCAN_CPORT=1` — SLCAN на CAN1; USB `/dev/ttyACM0` при цьому лишається MAVLink, не SLCAN
- `CAN_LOGLEVEL=0`
- `SERVO1_FUNCTION=74`, `SERVO2_FUNCTION=73`, `SERVO3_FUNCTION=74`, `SERVO4_FUNCTION=74`
- `MOT_PWM_TYPE=0`
- `CAN_D2_UC_NODE`, `CAN_D2_UC_ESC_BM`, `CAN_D2_UC_ESC_RV`, `CAN_D2_UC_ESC_OF`, `CAN_D2_UC_OPTION`: НЕДОСТУПНО

Історичний кеш DAY27 збігається з поточними `CAN_P1_DRIVER=1` і `CAN_D1_PROTOCOL=1`. Поточні значення взяті з live `PARAM_REQUEST_READ`, не з кешу.

### Сумісність Rover 4.7.2 і VESC CAN

Rover 4.7.2 на цьому Pixhawk уже працює з DroneCAN ESC: протокол драйвера 1 = 1, у потоці є `ESC_TELEMETRY_1_TO_4`.
Нативний CAN-протокол VESC не є окремим `CAN_Dx_PROTOCOL` ArduPilot. Сумісний шлях — VESC у режимі UAVCAN/DroneCAN.
Живий лічильник ESC підтверджує, що принаймні одна ESC-нода зараз відповідає DroneCAN телеметрією.
Це не доводить режим кожного VESC окремо і не читає конфігурацію VESC Tool.

### Чи бачить Pixhawk VESC C і VESC D

Pixhawk зараз бачить живу ESC-телеметрію лише в слоті індексу 2 повідомлення `ESC_TELEMETRY_1_TO_4`.
Слоти 0, 1 і 3 мають `count=0` і нульові поля.
`UAVCAN_NODE_STATUS` і `CAN_FRAME` у вікні спостереження не з'явились.
Обидва VESC C і VESC D як дві окремі живі CAN-ноди зараз не підтверджені.
Відповідність слота 2 саме VESC C чи саме VESC D не встановлена: окремого node ID у цьому MAVLink повідомленні немає.

### Фактичні значення CAN+MAVLink

Одиниці з діалекту pymavlink: voltage `cV`, current `cA`, temperature `degC`, rpm `rpm`, totalcurrent `mAh`.
Спостереження слота 2, останній follow-up count 28238:

| Поле | Слот 2 | Слоти 0/1/3 |
| --- | --- | --- |
| Напруга | 6500 cV = 65.00 V | НЕДОСТУПНО, count=0 |
| RPM | 0 | НЕДОСТУПНО, count=0 |
| Motor current | 0 cA = 0.00 A | НЕДОСТУПНО, count=0 |
| Battery current | НЕДОСТУПНО. Поле `totalcurrent` = 0 mAh, це не battery current VESC | НЕДОСТУПНО |
| Temperature | 18 degC. Це температура ESC у `ESC_TELEMETRY`, окреме поле MOSFET не передається | НЕДОСТУПНО, count=0 |
| Duty | НЕДОСТУПНО. У `ESC_TELEMETRY_1_TO_4` немає duty | НЕДОСТУПНО |
| Fault codes VESC | НЕДОСТУПНО. У повідомленні немає fault code. STATUSTEXT без CAN/VESC/ESC помилок у цьому вікні | НЕДОСТУПНО |

PWM як і раніше не є duty VESC.
Нульові RPM і струм слота 2 узгоджуються з відсутністю команди руху. Це не вимір duty.

Owner HTTP цих значень не містить. Практична реалізація без нового обладнання: read-only спостерігач `ESC_TELEMETRY_1_TO_4` на вільному `/dev/ttyACM0`, без зупинки Owner і без `PARAM_SET`. Duty цим шляхом не з'явиться.

### Чи потрібна зміна параметрів

Для вже видимої ESC-телеметрії зміна параметрів не потрібна. Поточні `CAN_P1_DRIVER=1` і `CAN_D1_PROTOCOL=1` уже дають DroneCAN на CAN1.
`PARAM_SET` не виконувався.

Запропонована зміна без застосування, лише якщо оператор підтвердить, що один із VESC фізично сидить на CAN2 Pixhawk:
`CAN_P2_DRIVER`: 0 → 2.
Зміст: увімкнути фізичний CAN2 на Second driver. `CAN_D2_PROTOCOL` уже 1 = DroneCAN.
Якщо обидва VESC сидять на CAN1, ця зміна не є першим кроком. Тоді відсутність другої ноди треба розбирати на боці VESC ID/режиму UAVCAN або проводки, без нового обладнання.

## Повторний read-only зріз CAN1

UTC 2026-12-14T11:13:48Z–11:14:11Z.
Boot знову `3a16863c-1c07-436b-8b0e-2325415dd751`.
Owner PID 962 не зупинявся. `/dev/ttyACM0` вільний. `sudo -n` FAIL, exclusive `/dev/ttyACM1` не відкривався.

Короткий зріз захистів до і після спостереження:

- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`

Повторно прочитані параметри без запису:

- `CAN_P1_DRIVER=1`
- `CAN_P2_DRIVER=0`
- `CAN_D1_PROTOCOL=1`
- `CAN_D2_PROTOCOL=1`
- `CAN_P1_BITRATE=1000000`
- `CAN_D1_UC_NODE=10`
- `CAN_D1_UC_ESC_BM=15`
- `CAN_D1_UC_ESC_OF=0`
- `CAN_D1_UC_ESC_RV=15`
- `CAN_SLCAN_CPORT=1`

`ESC_BM=15` і `ESC_OF=0` означають, що драйвер 1 готовий приймати ESC індекси 0..3. Це не доводить наявність двох живих нод.

### Видимі ноди

У потоці `/dev/ttyACM0` за 12 s:

- `ESC_TELEMETRY_1_TO_4`: 12 повідомлень
- `ESC_TELEMETRY_5_TO_8`: 0
- `ESC_STATUS`: 0
- `UAVCAN_NODE_STATUS`: 0
- `UAVCAN_NODE_INFO`: 0
- `CAN_FRAME` / `CANFD_FRAME`: 0

Живий лише слот індексу 2. Count зріс 34985 → 35519, після GetNodeInfo 35907.
Слоти 0, 1 і 3 лишились `count=0`.
Node ID у наявному потоці немає. Тому видима нода не отримує імені C чи D.

`MAV_CMD_UAVCAN_GET_NODE_INFO` = 5200 отримав `COMMAND_ACK` result 3 = UNSUPPORTED.
Після цієї read-only команди `UAVCAN_NODE_STATUS` і `UAVCAN_NODE_INFO` не з'явились.
Node ID лишаються НЕДОСТУПНО.

`NAMED_VALUE_INT` у цьому вікні: `UGVSTOPC1` 571, `UGVBRAKE03` 109. Це cutoff/brake TX, не телеметрія VESC.
`SERVO_OUTPUT_RAW` servo1/2/3/4=1500, servo5/6=999. Це PWM команди, не duty VESC.

### Телеметрія видимої ноди, слот 2

Одиниці: voltage `cV`, current `cA`, temperature `degC`.

| Поле | Слот 2 | Слоти 0/1/3 |
| --- | --- | --- |
| Напруга | 6493 cV = 64.93 V | НЕДОСТУПНО, count=0 |
| RPM | 0 | НЕДОСТУПНО, count=0 |
| Motor current | 0 cA = 0.00 A | НЕДОСТУПНО, count=0 |
| Battery current | НЕДОСТУПНО | НЕДОСТУПНО |
| Temperature | 18 degC у полі ESC | НЕДОСТУПНО, count=0 |
| MOSFET окремо | НЕДОСТУПНО | НЕДОСТУПНО |
| Duty | НЕДОСТУПНО | НЕДОСТУПНО |
| Fault codes VESC | НЕДОСТУПНО | НЕДОСТУПНО |

Попередній зріз мав 6500 cV. Поточний live вимір слота 2 = 6493 cV. Значення не усереднювались і не вигадувались.

### Чому друга нода може бути невидима

Оператор підтвердив, що обидва VESC на CAN1. Тому `CAN_P2_DRIVER=0` більше не є поясненням відсутності другої ноди.

Залишкові кандидати без запису параметрів:

1. Другий VESC не в режимі UAVCAN/DroneCAN і не шле `esc.Status`. Pixhawk тоді бачить лише одну DroneCAN ESC-ноду.
2. Обидва VESC мають однаковий DroneCAN node ID або однаковий ESC index. Тоді в `ESC_TELEMETRY` лишається один слот.
3. Другий VESC має ESC index поза 0..3 при `ESC_OF=0` і `ESC_BM=15`. Тоді його телеметрія не потрапляє в `ESC_TELEMETRY_1_TO_4`, а `ESC_TELEMETRY_5_TO_8` зараз відсутній.
4. Другий VESC не шле телеметрію Status, навіть якщо приймає команди.
5. Другий VESC має інший bitrate, ніж `CAN_P1_BITRATE=1000000`.
6. На спільній CAN1 є фізична проблема другого вузла: живлення є, CAN мовчить. Це перевіряється лише наявним read-only шляхом, без нового обладнання.
7. Інвентар node ID зараз недоступний: потік не несе `UAVCAN_NODE_STATUS`, GetNodeInfo UNSUPPORTED, SLCAN на USB не активний.

Жоден кандидат зараз не доведений. Доведеним лишається лише факт: видно один слот індексу 2.

## Read-only пошук node ID і ESC index

UTC 2026-12-14T11:16:10Z–11:17:13Z.
Boot знову `3a16863c-1c07-436b-8b0e-2325415dd751`.
Захисти до і після: HOLD/DISARMED, STOP latch, inhibit YES, APPLY 999/999, TX OFF, `movement_allowed=false`.
`PARAM_SET` не виконувався. CAN_FRAME forwarding не вмикався.

### Що перевірено без запису параметрів

- Наявний MAVLink потік `/dev/ttyACM0`
- Коротке вікно `ESC_TELEMETRY` 15 s
- Пошук файлів/скриптів на Pi: збігів `uavcan`/`dronecan`/`esc_telem`/`node_id`/`can_frame`/`vesc` = 0
- `candump` відсутній, `slcand` відсутній, CAN на Pi відсутній
- Повторний `PARAM_REQUEST_READ` serial/SLCAN параметрів
- `MAV_CMD_SET_MESSAGE_INTERVAL` для `UAVCAN_NODE_STATUS` і `UAVCAN_NODE_INFO`

### Результат короткого вікна

Живий як і раніше лише слот 2.
Count 42294 → 42974, пізніше 44763.
Напруга 6493 cV = 64.93 V, RPM 0, струм 0.00 A, температура 18 degC.
Слоти 0, 1, 3: `count=0`.
Друга нода не з'явилась.
`ESC_TELEMETRY_5_TO_8`, `UAVCAN_NODE_STATUS`, `UAVCAN_NODE_INFO`, `CAN_FRAME`: 0.

Node ID: НЕДОСТУПНО.
ESC index видимої телеметрії: слот 2. Це індекс MAVLink слота, не підтверджений DroneCAN node ID і не ім'я C/D.
ESC index другої ноди: НЕДОСТУПНО.

`SET_MESSAGE_INTERVAL` для msgid 310 і 311 отримав `COMMAND_ACK` result 2 = DENIED.
Потік node status не з'явився.

### Чому discovery зараз зупиняється

Поточні значення:

- `SERIAL0_PROTOCOL=2` MAVLink2. Це USB шлях Owner. Не змінювати.
- `SERIAL1_PROTOCOL=2` MAVLink2
- `SERIAL2_PROTOCOL=23` RCIN. Не змінювати.
- `SERIAL3_PROTOCOL=5`, `SERIAL4_PROTOCOL=5`
- `SERIAL5_PROTOCOL=-1`, `SERIAL6_PROTOCOL=-1`
- `CAN_SLCAN_CPORT=1`
- `CAN_SLCAN_SERNUM=-1` — SLCAN не прив'язаний до serial
- `CAN_SLCAN_TIMOUT=2`
- `CAN_P1_OPTIONS=0`
- `CAN_D1_UC_OPTION=0`
- `CAN_LOGLEVEL=0`
- `LOG_DISARMED=0`

Наявний потік уже несе ESC телеметрію одного слота і не несе node ID.
Увімкнення SLCAN або `CAN_FRAME` forwarding потребує `PARAM_SET`.
Тому discovery node ID через CAN_FRAME/SLCAN зараз зупинено. Параметри не змінювались.

Точний текст потрібного допуску, без застосування:

```
Допуск на read-only SLCAN/CAN_FRAME discovery, boot 3a16863c-1c07-436b-8b0e-2325415dd751.

Підтверджую фізично зараз:
- колеса нерухомі
- обидва гальма затиснуті
- фізичний STOP досяжний
- оператор присутній
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі
- правий стік у нейтралі
- обидва VESC на CAN1
- обидва VESC у CAN/UAVCAN
- node ID і ESC index зараз невідомі

Допускаю лише PARAM_SET для увімкнення наявного SLCAN/CAN_FRAME forwarding, щоб прочитати node ID та ESC index.
Не допускаю зміну SERIAL0_PROTOCOL і SERIAL2_PROTOCOL.
Не допускаю ARM, RELEASE, STOP RESET, рух, зміну параметрів VESC, safety bypass.

Перед записом мають бути збережені rollback:
SERIAL0_PROTOCOL=2
SERIAL1_PROTOCOL=2
SERIAL2_PROTOCOL=23
SERIAL5_PROTOCOL=-1
SERIAL6_PROTOCOL=-1
CAN_SLCAN_CPORT=1
CAN_SLCAN_SERNUM=-1
CAN_SLCAN_TIMOUT=2

Точний serial для SLCAN застосовується лише після окремого підтвердження, що цей serial вільний і не є USB Owner та не є RCIN.
```

## Допуск SLCAN отримано, запис зупинено через sudo

UTC 2026-12-14T11:18:36Z.
Оператор допустив read-only SLCAN/CAN_FRAME discovery на boot `3a16863c-1c07-436b-8b0e-2325415dd751`.
Фізичне підтвердження отримано: колеса нерухомі, обидва гальма затиснуті, фізичний STOP досяжний, оператор присутній, SA/SB/SC/SD вгору, обидва стіки в нейтралі, обидва VESC на CAN1 і в CAN/UAVCAN, node ID і ESC index невідомі.

Повторний live зріз:

- boot той самий: `3a16863c-1c07-436b-8b0e-2325415dd751`
- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, `/dev/ttyACM1`
- `sudo -n true` = FAIL, пароль потрібен

Через `sudo -n` FAIL роботу зупинено до будь-якого `PARAM_SET`.
Обходу пароля немає. Оператор має виконати `sudo -v`.
Вільний serial для SLCAN не підтверджувався як крок запису.
Rollback не застосовувався, бо запису не було.
SLCAN не вмикався. CAN_FRAME window не відкривався.
`SERIAL0_PROTOCOL` і `SERIAL2_PROTOCOL` не змінювались.
ARM, RELEASE, STOP RESET, рух, зміна параметрів VESC і safety bypass не виконувались.

Node ID: НЕДОСТУПНО.
ESC index другої ноди: НЕДОСТУПНО.
Друга нода як і раніше не підтверджена цим кроком.

## SLCAN/CAN_FRAME discovery після `sudo -n` PASS

UTC 2026-12-14T11:21:28Z–11:23:12Z.
Оператор підтвердив, що `sudo -v` виконано. Повторний `sudo -n true` = PASS.
Boot лишився `3a16863c-1c07-436b-8b0e-2325415dd751`.
ARM, RELEASE, STOP RESET, рух, зміна параметрів VESC і safety bypass не виконувались.
`SERIAL0_PROTOCOL` і `SERIAL2_PROTOCOL` не змінювались.

### Вільний serial

Live перевірка перед вікном кадрів:

- `/dev/ttyACM0` існує, USB interface `00`, власника немає
- `/dev/ttyACM1` існує, USB interface `02`, тримає Owner PID 962
- `SERIAL2_PROTOCOL=23` = RCIN. Це не USB serial і не `/dev/ttyACM0`
- `SERIAL0_PROTOCOL=2` лишається MAVLink2

Вільний serial для цього кроку: `/dev/ttyACM0`.
Він не є USB Owner і не є RCIN.
`/dev/ttyACM1` не відкривався.

### Rollback і PARAM_SET

Перед вікном збережено rollback:

- `SERIAL0_PROTOCOL=2`
- `SERIAL1_PROTOCOL=2`
- `SERIAL2_PROTOCOL=23`
- `SERIAL3_PROTOCOL=5`
- `SERIAL4_PROTOCOL=5`
- `SERIAL5_PROTOCOL=-1`
- `SERIAL6_PROTOCOL=-1`
- `SERIAL7_PROTOCOL=2`
- `CAN_SLCAN_CPORT=1`
- `CAN_SLCAN_SERNUM=-1`
- `CAN_SLCAN_TIMOUT=2`
- `CAN_P1_DRIVER=1`
- `CAN_P2_DRIVER=0`
- `CAN_D1_PROTOCOL=1`
- `CAN_D1_UC_NODE=10`
- `CAN_D1_UC_ESC_BM=15`
- `CAN_D1_UC_ESC_OF=0`
- `CAN_D1_UC_ESC_RV=15`

Мінімальний `PARAM_SET` = жоден запис.
Причина: на вільному `/dev/ttyACM0` уже працює MAVLink `MAV_CMD_CAN_FORWARD`.
SLCAN на serial не вмикався. `CAN_SLCAN_SERNUM` лишився `-1`.
Після вікна всі rollback-значення збіглися. Розбіжностей немає.
Відновлювати записані параметри не було чого: запису не було.

### Вікно CAN_FRAME

`MAV_CMD_CAN_FORWARD` bus 1: `COMMAND_ACK` result 0.
Коротке вікно 8 s на `/dev/ttyACM0`.
Після вікна forwarding вимкнено: `COMMAND_ACK` result 0, залишкових `CAN_FRAME` = 0.

Перше вікно 11:21:28Z дало 3689 кадрів і ті самі source node 1 та 10.
Поля `esc.Status` з того вікна не використані: багатокадровий CRC тоді не знімався.

Підтверджене вікно 11:22:59Z–11:23:12Z:

- кадрів: 3689
- зібраних UAVCAN transfer: 882
- toggle fail: 0
- CRC missing: 0
- source ID: лише `1` і `10`
- node `10` = `CAN_D1_UC_NODE`, це Pixhawk
- node `1` = єдина інша видима нода

### Node ID

| Node ID | Хто | Доказ |
| --- | --- | --- |
| 10 | Pixhawk / ArduPilot | `CAN_D1_UC_NODE=10`, NodeStatus uptime 5323 s, health 0, mode 0 |
| 1 | VESC | NodeStatus uptime 5337 s, health 0, mode 0; GetNodeInfo name `org.vesc.FSESC_75_200_ALU` |

GetNodeInfo node 1, відповідь на CAN між node 10 і node 1:

- software_version 7.1
- optional_field_flags 3
- vcs_commit 1
- image_crc 0
- hardware_version 0.0
- unique_id `28005600075045335632332000000000`
- certificate length 0
- name `org.vesc.FSESC_75_200_ALU`

MAVLink `MAV_CMD_UAVCAN_GET_NODE_INFO` раніше був UNSUPPORTED. Ім'я взяте з CAN GetNodeInfo, не з MAVLink node info.
Другого VESC node ID у вікні немає.
Тотожність C/D не встановлена. Node 1 не названий C і не названий D.

### ESC index

Єдиний `uavcan.equipment.esc.Status` dtype 1034:

- source node 1
- 246 зібраних transfer
- `esc_index=4`
- інших `esc_index` немає

`CAN_D1_UC_ESC_BM=15` покриває індекси 0..3. Індекс 4 у цю маску не входить.
MAVLink у тому самому вікні як і раніше показує живий слот 2 `ESC_TELEMETRY_1_TO_4`, count 62020.
Слоти 0, 1 і 3 мають count 0.
Відповідність DroneCAN `esc_index=4` і MAVLink слота 2 не встановлена. Обидва числа записані як спостережені факти.
ESC index другої ноди: НЕДОСТУПНО.

### Телеметрія з CAN і MAVLink

Останній зібраний `esc.Status` node 1 / `esc_index=4`:

| Поле | Значення |
| --- | --- |
| voltage | 64.875 V |
| current | 0.0 A |
| temperature | 292.25 K = 19.10 degC. Це поле ESC temperature, не окремий MOSFET |
| rpm | 0 |
| power_rating_pct | 0. Це не duty |
| error_count | 0 |
| duty | НЕДОСТУПНО. У `esc.Status` немає duty |
| battery current | НЕДОСТУПНО |
| MOSFET окремо | НЕДОСТУПНО |
| VESC fault code name | НЕДОСТУПНО |

Останній MAVLink слот 2 у тому самому вікні:

- voltage 6493 cV = 64.93 V
- rpm 0
- current 0 cA = 0.00 A
- temperature 19 degC
- totalcurrent 0 mAh. Це не battery current VESC

Значення CAN і MAVLink не усереднювались.
`esc.Status` current 0.0 A збігається з нульовим струмом слота 2. Battery current цим полем не названий.

Node 1 також шле dtype 20601, 68 байт, 245 transfer. Перші два байти мають те саме float16 кодування напруги 64.875 V. DSDL цього dtype не ідентифікований. Поля duty/fault/MOSFET з dtype 20601 не читались і не вигадувались.

Node 10 шле `esc.RawCommand` dtype 1030 з нульовим payload. Це командний кадр автопілота, не duty VESC.

### Захисти після вікна

- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, `/dev/ttyACM1`, NRestarts 0
- `PARAM_SET` не виконувався
- CAN forwarding вимкнений

## Повторний read-only пошук другого VESC node

UTC 2026-12-14T11:43:33Z–11:44:18Z.
Оператор підтвердив: обидва VESC зараз фізично під живленням і мають індикацію.
Це заява оператора. Індикація не є виміром CAN TX.
Boot повторно прочитаний: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`PARAM_SET` не виконувався. `CAN_P2_DRIVER`, `SERIAL0_PROTOCOL` і `SERIAL2_PROTOCOL` не змінювались.
ARM, RELEASE, STOP RESET, рух і запит руху стіків не виконувались.
Нове обладнання не додавалось.

### Захисти до вікна

- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, active/running, NRestarts 0

`sudo -n true` на цьому зрізі знову FAIL. Для read-only `CAN_FORWARD` пароль не знадобився.
Exclusive `fuser` через sudo не знімався. Обходу пароля немає.

### Serial і USB

- `/dev/ttyACM0` interface `00`, у читабельних `/proc/*/fd` власника немає
- `/dev/ttyACM1` interface `02`, Owner PID 962
- `SERIAL2_PROTOCOL=23` = RCIN
- USB: hub, MyMedia MyUSB Drive, Holybro Pixhawk6C
- VESC USB немає

Вільний шлях вікна: `/dev/ttyACM0`. `/dev/ttyACM1` не відкривався.

Параметри до і після вікна збіглися:
`CAN_P1_DRIVER=1`, `CAN_P2_DRIVER=0`, `CAN_D1_PROTOCOL=1`, `CAN_P1_BITRATE=1000000`,
`CAN_D1_UC_NODE=10`, `CAN_D1_UC_ESC_BM=15`, `CAN_D1_UC_ESC_OF=0`, `CAN_D1_UC_ESC_RV=15`,
`CAN_SLCAN_SERNUM=-1`, `SERIAL0_PROTOCOL=2`, `SERIAL2_PROTOCOL=23`.

### Вікно CAN_FORWARD

`MAV_CMD_CAN_FORWARD` bus 1: ACK result 0.
8 s, 3689 кадрів, усі extended, bus 0.
Не-extended ID: 0.
Source ID лише `1` і `10`. Інших source: 0.
Node ID 0 / anonymous allocation: немає.
Toggle fail 0. CRC missing 0. Transfer 881.

NodeStatus:
- node 1: uptime 6572 s, health 0, mode 0
- node 10: uptime 6556 s, health 0, mode 0
Інших NodeStatus немає.

`esc.Status`:
- лише source node 1
- `esc_index=4`
- 246 transfer
- інших `esc_index` немає

GetNodeInfo:
- відповідь лише від node 1 до node 10
- name `org.vesc.FSESC_75_200_ALU`
- software 7.1
- unique_id `28005600075045335632332000000000`
- запит GetNodeInfo від node 10 був лише до dest 1
- GetNodeInfo другого VESC немає

Другий VESC node ID: відсутній.
`SECOND_VESC_NODE_PRESENT=False`.

Після вікна forwarding вимкнено: ACK result 0, залишкових `CAN_FRAME` = 0.

### Нова телеметрія цього вікна

Останній `esc.Status` node 1 / `esc_index=4`:

| Поле | Значення |
| --- | --- |
| voltage | 64.8125 V |
| current | 0.0 A |
| temperature | 292.75 K = 19.60 degC |
| rpm | 0 |
| power_rating_pct | 0. Це не duty |
| error_count | 0 |
| duty | НЕДОСТУПНО |
| battery current | НЕДОСТУПНО |
| MOSFET окремо | НЕДОСТУПНО |
| VESC fault code name | НЕДОСТУПНО |

MAVLink слот 2 `ESC_TELEMETRY_1_TO_4`:
- voltage 6481 cV = 64.81 V
- current 0 cA = 0.00 A
- rpm 0
- temperature 19 degC
- count 56393
- слоти 0, 1, 3: count 0
- `ESC_TELEMETRY_5_TO_8` у цьому вікні не з'явився

Поле `count` у діалекті є `uint16`. Попереднє вікно мало count 62020. Поточне 56393. Переповнення `uint16` можливе, але цей зріз його окремо не доводить.
Значення не усереднювались. Другої ноди ці поля не додають.

### Захисти після вікна

- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, NRestarts 0
- `PARAM_SET` не виконувався

### Що ще можна перевірити без PARAM_SET і без нового обладнання

Уже перевірено цим зрізом і попереднім CAN_FRAME:
другий source ID на CAN1 відсутній, чужих кадрів немає, VESC USB немає.

Залишкові причини, які ще можна розбирати без `PARAM_SET` і без нового обладнання:

1. Обидва VESC можуть мати однаковий DroneCAN node ID 1. Тоді raw CAN показує один source. У цьому вікні toggle/CRC збоїв не було. Колізія не доведена і не виключена.
2. Другий VESC має живлення та індикацію, але не передає жодного CAN кадру. Це узгоджується з нулем чужих source ID. Програмний шлях не бачить мовчазний вузол.
3. Фізична перевірка вже наявного CAN-роз'єму і вже наявної CAN-пари другого VESC. Новий кабель і новий адаптер не додаються. Агент проводку не чіпає.

Ці причини не є виміром режиму VESC.

Що зараз прочитати не можна:
CAN mode, node ID, ESC index і bitrate кожного VESC читаються через VESC Tool.
Наявного VESC USB/COM зараз немає. Тому ці налаштування другого VESC зараз НЕДОСТУПНО.
`CAN_P2_DRIVER` не змінювався: оператор заявив обидва VESC на CAN1, а запис параметрів у цьому кроці заборонений.

## Підтвердження CAN-пари другого VESC без нового CAN-вікна

Оператор підтвердив після повторного CAN-зрізу:

- уже наявна CAN-пара другого VESC на місці
- уже наявний CAN-роз'єм другого VESC на місці
- видимих пошкоджень немає
- обидва VESC під живленням і мають індикацію

Це заява оператора. Вона закриває попередній крок візуальної перевірки проводки.
Вона не є виміром CAN TX другого VESC і не дає його node ID.

Нове `CAN_FORWARD` вікно не відкривалось.
Автоматичні повторні зрізи не запускались.
`PARAM_SET` не виконувався.
ARM, RELEASE, STOP RESET, рух і запит руху стіків не виконувались.
Нове обладнання не додавалось.
Новий live snapshot захистів не знімався: цей крок лише фіксує заяву оператора і вже записані факти.

На CAN як і раніше видно лише:

- Pixhawk node 10
- VESC node 1, `org.vesc.FSESC_75_200_ALU`, software 7.1, `esc_index=4`

Другий VESC node ID лишається відсутнім.

### Залишкові недоведені причини

1. Можлива колізія однакового node ID 1 на обох VESC. Raw CAN тоді показує один source. Це не доведено і не виключено.
2. Другий VESC мовчить на CAN попри живлення, індикацію і візуально цілу вже наявну проводку.
3. CAN mode, node ID, ESC index і bitrate на боці VESC зараз не читаються: наявного VESC USB/COM немає.

Ці причини не є виміром режиму другого VESC.
Повтор того самого `CAN_FORWARD` вікна цих причин не розрізнить.

### Чи є наявний невикористаний VESC USB шлях

За вже записаним інвентарем цього boot:

- Pi USB: hub, MyMedia MyUSB Drive, Holybro Pixhawk6C. VESC USB немає.
- Pi serial: `/dev/ttyACM0` і `/dev/ttyACM1` — Pixhawk. `/dev/ttyAMA10` — бортовий UART, не VESC.
- Windows COM: портів немає.
- Windows USB: VESC/STM/USB-Serial немає.
- VESC Tool на Pi відсутній.
- VESC Tool на Windows є як файл, процесу і з'єднання немає.

Наявного підключеного і невикористаного VESC USB/COM шляху зараз немає.
Тому VESC Tool зараз використати не можна.

Якщо на ровері вже є власний USB-кабель VESC і USB-порт VESC, але кабель зараз не підключений і пристрій не з'являється в USB, це був би наявний невикористаний шлях без нового обладнання.
Такий кабель цим звітом не підтверджений. Агент його не підключає.
Використання цього шляху можливе лише після окремого допуску оператора.
Без такого наявного кабелю єдиний шлях читання VESC-налаштувань лишається VESC Tool, і зараз його немає чим відкрити.

## Залишкові блокери на момент до читання USB/VESC Tool

- На CAN видно лише Pixhawk node 10 і VESC node 1. Другий VESC node ID відсутній.
- Оператор підтвердив: CAN-пара і CAN-роз'єм другого VESC на місці, видимих пошкоджень немає. Це не доказ CAN TX.
- Обидва VESC під живленням і мають індикацію. Індикація не є виміром CAN TX.
- C і D не ідентифіковані. Node 1 не названий C і не названий D.
- DroneCAN `esc_index=4`. MAVLink живий слот 2. Відповідність цих номерів не встановлена.
- ESC index другої ноди: НЕДОСТУПНО.
- Можлива колізія однакового node ID 1 не доведена і не виключена.
- Другий VESC може мовчати на CAN попри живлення та візуально цілу проводку. Це не доведено як єдина причина.
- CAN mode / node ID / ESC index другого VESC через VESC Tool зараз НЕДОСТУПНО: наявного підключеного VESC USB/COM немає.
- Duty VESC: НЕДОСТУПНО. `DUTY_NOT_OBSERVED`.
- VESC fault code name: НЕДОСТУПНО. Є лише `esc.Status error_count=0`.
- Battery current VESC: НЕДОСТУПНО.
- MOSFET temperature як окреме поле: НЕДОСТУПНО. Є ESC temperature 19.60 degC у `esc.Status` і 19 degC у MAVLink слоті 2.
- Фактичні ліміти VESC не прочитані.
- Фактичний duty ±0.02 не підтверджений.
- HTTP Owner не публікує ESC телеметрію.
- MAVLink GetNodeInfo лишається UNSUPPORTED. Ім'я node 1 взяте з CAN GetNodeInfo.
- dtype 20601 не розібраний: DSDL не ідентифікований.
- VESC Tool без USB/COM як і раніше не використовується.
- Повтор того самого `CAN_FORWARD` вікна не виконується.
- Exclusive `/dev/ttyACM1` не відкривався.
- Production traction не є live motion path.
- Drive acceptance і перший рух не відкривались.
- `native_elrs_interlock=UNVERIFIED`.
- `physical_drive_interlocked=false`.
- ARM, RELEASE, STOP RESET, рух лишаються забороненими.

## Наступна конкретна практична дія на момент до читання USB/VESC Tool

Наступний безпечний крок без руху, без `PARAM_SET`, без нового `CAN_FORWARD` і без нового обладнання:

1. Не повторювати те саме CAN_FORWARD вікно. Воно вже двічі показало лише node 10 і node 1.
2. Не змінювати `CAN_P2_DRIVER`, `SERIAL0_PROTOCOL` і `SERIAL2_PROTOCOL`.
3. Не займати USB Owner `/dev/ttyACM1` і RCIN.
4. Оператор підтверджує, чи на ровері вже є власний непідключений USB-кабель VESC і USB-порт VESC. Агент кабелі не підключає.
5. Якщо такий уже наявний USB шлях є, його можна описати як невикористаний VESC USB. Читати через нього VESC Tool можна лише після окремого допуску. Зараз цей шлях не використовується.
6. Якщо такого вже наявного USB шляху немає, зупинитись: VESC Tool лишається єдиним шляхом читання CAN mode / node ID / ESC index, і відкрити його зараз нічим. Нове обладнання не додається.
7. Не називати node 1 як C або D.
8. Duty ±0.02 і ліміти VESC лишаються відкритими. PWM як і раніше не є duty.
9. Motor acceptance і active traction cutoff лише після фактичного duty, видимості обох приводів і окремих допусків.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## Конфігурація VESC після читання оператором через USB і VESC Tool

Оператор прочитав обидві конфігурації VESC через USB і VESC Tool.
Це заява оператора. Агент VESC параметри не читав повторно і не записував.
Попередні аудити і те саме CAN discovery вікно не повторювались.
`PARAM_SET` не виконувався. ARM, RELEASE, STOP RESET і рух не виконувались.
VESC ID зараз не змінювався.

Заява оператора:

| VESC | VESC ID | UAVCAN ESC Index | CAN Mode | CAN Baud | APP | Raw Throttle Mode | Timeout |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Лівий | 0 | 1 | UAVCAN | 1M | UART | Current Control | 1000 ms |
| Правий | 1 | 2 | UAVCAN | 1M | UART | Current Control | 1000 ms |

Лівий/правий тут є назвами оператора. Відповідність Motor C / Motor D цим читанням окремо не вимірювалась.

### VESC ID і UAVCAN/DroneCAN node ID для firmware 7.1

Видима нода раніше дала GetNodeInfo `software_version` 7.1.
Це відповідає VESC firmware 7.01: `FW_VERSION_MAJOR=7`, `FW_VERSION_MINOR=01`.
Джерело firmware 7.01, commit `65d0f3ff770d` (`Beta 7.01`):

- `canard_driver.c`: `canardSetLocalNodeID(&canard_ins, conf->controller_id);`
- `controller_id` у таблиці параметрів VESC має діапазон 0..253
- `libcanard` приймає node ID лише 1..127
- `CANARD_BROADCAST_NODE_ID=0`
- якщо local node ID лишається 0, `canardBroadcast` для payload довшого за 7 байт повертає `CANARD_ERROR_NODE_ID_NOT_SET`
- `esc.Status` має розмір до 14 байт
- GetNodeInfo response також довший за 7 байт
- dynamic node ID allocation у цьому firmware закоментований і ID 0 сам не призначає

Отже для встановленого firmware 7.1 / 7.01:
VESC ID = `controller_id` = локальний UAVCAN/DroneCAN node ID, якщо значення входить у 1..127.

Спостережений збіг: правий VESC ID=1 і видима CAN нода 1.

VESC ID 0 є допустимим числом у полі VESC, але не є допустимим DroneCAN node ID.
Конкретна причина: libcanard не встановлює local node ID 0, бо мінімум = 1. Тоді багатокадрові повідомлення, зокрема `esc.Status` і GetNodeInfo, не можуть бути відправлені як звичайна нода.
Це пояснює відсутність лівого VESC на шині: node ID лівого VESC не з'явився, бо заявлений ID=0 не є валідним DroneCAN node ID.

### Запропонована зміна ID

Запропоновано: лівий VESC ID 0 → 2, правий лишається ID=1.

Перевірка за вже спостереженою шиною, без нового CAN вікна:

- видимі node ID: 1 і 10
- node 2 на шині не спостерігався
- Pixhawk node = 10
- правий ID=1 уже зайнятий правою нодою і не змінюється
- ID 2 входить у 1..127
- ID 2 не збігається з 1 і не збігається з 10

Запропонована пара left ID=2 / right ID=1 валідна для цієї шини.
Зміна зараз не виконувалась.

### ESC Index 1/2 і карта Pixhawk Rover 4.7.2

Поточні параметри, без зміни:
`CAN_D1_UC_ESC_BM=15`, `CAN_D1_UC_ESC_OF=0`, `CAN_D1_UC_ESC_RV=15`.

Rover 4.7.2 `AP_DroneCAN::handle_ESC_status`:
`esc_index = msg.esc_index + ESC_OF`.
При `ESC_OF=0` телеметричний індекс = `msg.esc_index`.

`AP_ESC_Telem::send_esc_telemetry_mavlink`:
`ESC_TELEMETRY_1_TO_4` несе індекси 0..3 у слотах масиву 0..3.
Живий MAVLink слот 2 тому означає телеметричний індекс 2.

VESC firmware 7.01 публікує `status.esc_index = uavcan_esc_index`.
Правий UAVCAN ESC Index=2 збігається з живим MAVLink слотом 2.

Лівий UAVCAN ESC Index=1 після появи валідної ноди має дати MAVLink слот 1.
Зараз лівий слот 1 порожній, бо ліва нода не передає `esc.Status`.

`ESC_BM=15` має біти 0..3, тобто індекси 0..3. Index 1 і Index 2 входять у цю маску.
`ESC_RV=15` позначає реверсивні ESC на тих самих каналах. Параметри не змінювались.

Командна карта Rover 4.7.2 при `ESC_OF=0`:
`RawCommand.cmd[k]` береться з servo channel k.
VESC 7.01 слухає `cmd.data[uavcan_esc_index]`.

Уже прочитані функції виходів:
- `SERVO1_FUNCTION=74` ThrottleRight, channel index 0
- `SERVO2_FUNCTION=73` ThrottleLeft, channel index 1
- `SERVO3_FUNCTION=74` ThrottleRight, channel index 2
- `SERVO4_FUNCTION=74` ThrottleRight, channel index 3

Тому:
- лівий ESC Index=1 відповідає `SERVO2` / ThrottleLeft
- правий ESC Index=2 відповідає `SERVO3` / ThrottleRight
- правий Index=2 не є `SERVO1`, хоча `SERVO1` також має ThrottleRight

Попередній бітовий розбір CAN дав `esc_index=4`. Це не збігається з картою Rover 4.7.2, живим слотом 2 і заявленим правим Index=2.
Після допущеної зміни ID короткий CAN check має повторно зняти `esc_index` з кадрів обох VESC. Зараз цей розбір не переписується новим вікном.

### Безпечна процедура зміни ID, без виконання

1. HOLD / DISARMED лишаються.
2. Тяга заблокована: STOP latch, inhibit, APPLY 999/999, `movement_allowed=false`.
3. Мотори без команди. SA вгору, SB вгору, SC вгору, SD вгору. Лівий стік у нейтралі. Правий стік у нейтралі.
4. Оператор сам працює у VESC Tool. Агент параметри VESC не пише, доки немає окремого допуску.
5. Змінюється лише лівий VESC ID: 0 → 2. Правий ID=1 не змінюється. ESC Index не змінюється.
6. Pixhawk `PARAM_SET` не виконується.
7. Після окремо допущеної зміни ID агент робить короткий CAN check обох VESC. Це вже інше вікно, не повтор старого discovery без зміни ID.

Точний текст допуску, без застосування:

```
Допуск на зміну VESC ID лівого привода, boot 3a16863c-1c07-436b-8b0e-2325415dd751.

Підтверджую фізично зараз:
- колеса нерухомі
- обидва гальма затиснуті
- фізичний STOP досяжний
- оператор присутній
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі
- правий стік у нейтралі
- HOLD / DISARMED
- тяга заблокована
- мотори без команди
- лівий VESC зараз ID=0, UAVCAN ESC Index=1
- правий VESC зараз ID=1, UAVCAN ESC Index=2
- обидва VESC у CAN Mode UAVCAN, CAN Baud 1M

Допускаю лише зміну лівого VESC ID з 0 на 2 через VESC Tool руками оператора.
Правий VESC ID=1 не змінювати.
UAVCAN ESC Index не змінювати.
Інші параметри VESC не змінювати.
Pixhawk PARAM_SET не допускаю.
Не допускаю ARM, RELEASE, STOP RESET, рух, safety bypass.

Після запису оператор повторно читає обидва VESC у VESC Tool і підтверджує:
лівий ID=2, правий ID=1, ESC Index без змін.
Після цього агент може виконати один короткий CAN check обох VESC.
```

## Залишкові блокери після читання конфігурації VESC

- Лівий VESC ID=0 не є валідним DroneCAN node ID. Зміна ID ще не допущена і не виконана.
- На CAN як і раніше підтверджені лише попередні вікна: Pixhawk node 10 і VESC node 1.
- Правий VESC ID=1 збігається з видимою нодою 1.
- Правий ESC Index=2 збігається з MAVLink слотом 2.
- Лівий ESC Index=1 ще не підтверджений живим слотом 1, бо ліва нода відсутня.
- Попередній CAN розбір `esc_index=4` не збігається зі слотом 2 і правим Index=2. Повторна перевірка лише після зміни ID.
- Duty VESC: НЕДОСТУПНО. `DUTY_NOT_OBSERVED`.
- Фактичний duty ±0.02 не підтверджений.
- ARM, RELEASE, STOP RESET, рух лишаються забороненими.

## Наступна конкретна практична дія після цього розбору

1. Не змінювати VESC ID зараз.
2. Не повторювати старе CAN discovery вікно до допущеної зміни ID.
3. Не виконувати Pixhawk `PARAM_SET`.
4. Оператор дає точний текст допуску вище, якщо зміна лівого ID 0 → 2 дозволена.
5. Після допуску оператор сам змінює лише лівий VESC ID у VESC Tool і перечитує обидва VESC.
6. Лише після цього агент робить один короткий CAN check обох VESC.
7. ARM і рух не відкривати.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## Короткий CAN check після зміни VESC ID

Оператор змінив конфігурацію через VESC Tool і повідомив результат запису.
Агент VESC Tool повторно не читав.
На Pi VESC USB немає.
Windows `GetPortNames` у цьому зрізі порожній.
Windows PnP USB у цьому зрізі не завершився: timeout 25 s. Тому Windows USB інвентар цього зрізу НЕДОСТУПНО.
Заява оператора записана як підтвердження оператора, не як вимір агента.

Заява оператора після запису:

| VESC | VESC ID | UAVCAN ESC Index | CAN Mode | CAN Baud |
| --- | --- | --- | --- | --- |
| Лівий | 2, було 0 | 1 | UAVCAN and VESC | 1M |
| Правий | 1, без зміни | 2 | UAVCAN and VESC | 1M |

CAN Mode назад на UAVCAN не повертався.
Інші параметри агент не змінював.
Попередні аудити і перевірки пульта не повторювались.
ARM, RELEASE, STOP RESET і рух не виконувались.
`PARAM_SET` не виконувався.

Приватний доказ:
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\can-check-after-id-change.txt`
SHA256 `57ae19ef5de985e3dcead5405e13c8d95ea572cbe9cf9718d88bae46df332c48`.

### Live зріз

UTC 2026-12-14T12:53:18Z–12:53:33Z.
Boot повторно прочитаний: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = FAIL. Exclusive/root для цього read-only вікна не знадобився.
`/dev/ttyACM0` вільний. Owner PID 962 тримає `/dev/ttyACM1`.
USB Pi: hub, MyMedia, Holybro Pixhawk6C. VESC USB немає.

Захисти до і після:

- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, NRestarts 0

Параметри Pixhawk до і після збіглися:
`SERIAL0_PROTOCOL=2`, `SERIAL2_PROTOCOL=23`, `CAN_P1_DRIVER=1`, `CAN_P2_DRIVER=0`,
`CAN_D1_PROTOCOL=1`, `CAN_P1_BITRATE=1000000`, `CAN_D1_UC_NODE=10`,
`CAN_D1_UC_ESC_BM=15`, `CAN_D1_UC_ESC_OF=0`, `CAN_D1_UC_ESC_RV=15`,
`SERVO1_FUNCTION=74`, `SERVO2_FUNCTION=73`, `SERVO3_FUNCTION=74`, `SERVO4_FUNCTION=74`.

### Ноди

`MAV_CMD_CAN_FORWARD` bus 1: ACK result 0.
8 s, 6820 кадрів.
Після вікна forwarding вимкнено: ACK result 0, залишкових `CAN_FRAME` = 0.

Source ID: `1`, `2`, `10`.

| Node | Присутність | NodeStatus uptime | Примітка |
| --- | --- | --- | --- |
| 10 | присутній | 10743 s | Pixhawk, `CAN_D1_UC_NODE=10` |
| 1 | присутній | 129 s | правий VESC за заявою оператора ID=1; RTData `vesc_id=1` |
| 2 | присутній | 125 s | лівий VESC за заявою оператора ID=2; RTData `vesc_id=2` |

GetNodeInfo у цьому вікні прийшов лише від node 1: `org.vesc.FSESC_75_200_ALU`, software 7.1.
GetNodeInfo node 2: НЕДОСТУПНО.

Короткий uptime node 1 і node 2 записаний як спостереження. Причину короткого uptime цей зріз окремо не доводить.

### Телеметрія обох контролерів

MAVLink `ESC_TELEMETRY_1_TO_4`:

| Слот | Count | Voltage | RPM | Current | Temperature |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | НЕДОСТУПНО | НЕДОСТУПНО | НЕДОСТУПНО | НЕДОСТУПНО |
| 1 | 13971 | 6431 cV = 64.31 V | 0 | 0.00 A | 17 degC |
| 2 | 62910 | 6456 cV = 64.56 V | 0 | 0.00 A | 17 degC |
| 3 | 0 | НЕДОСТУПНО | НЕДОСТУПНО | НЕДОСТУПНО | НЕДОСТУПНО |

`ESC_TELEMETRY_5_TO_8` не з'явився.

`esc.Status`:

| Node | Voltage | Current | RPM | ESC temperature | error_count | decoded esc_index |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 64.5625 V | 0.0 A | 0 | 17.60 degC | 0 | 4 |
| 2 | 64.3125 V | 0.0 A | 0 | 17.85 degC | 0 | 2 |

UAVCAN `vesc.RTData` dtype 20601, обидві ноди:

| Node | volt_in | curr_motor | curr_in | rpm | duty | temp_mos_max | fault_code | vesc_id |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 64.5625 V | 0.0 A | 0.0 A | 0 | -0.000210 | 17.5 degC | 0 | 1 |
| 2 | 64.3125 V | 0.0 A | 0.0 A | 0 | 0.000560 | 17.828125 degC | 0 | 2 |

`curr_in` є полем RTData вхідного струму. Окреме ім'я battery current у MAVLink як і раніше НЕДОСТУПНО.
MAVLink `totalcurrent` = 0 mAh. Це не battery current VESC.
Fault: RTData `fault_code=0` обох нод; `esc.Status` `error_count=0`; NodeStatus health=0, vendor_specific_status_code=0.
Температура: `esc.Status` 17.60 / 17.85 degC; RTData `temp_mos_max` 17.5 / 17.828125 degC.
`temp_motor_max` у RTData: node 1 = -86.25 degC, node 2 = -65.9375 degC. Це спостережені поля, не підтверджена температура двигуна.
PWM не є duty.
Нативні пакети VESC STATUS у цьому вікні: 0.

Напруга слота 1 = 64.31 V збігається з node 2.
Напруга слота 2 = 64.56 V збігається з node 1.
Значення не усереднювались.

### ESC Index і фізичні приводи

Заява оператора: лівий Index=1, правий Index=2.
Карта Rover 4.7.2 при `ESC_OF=0`: телеметричний слот = `msg.esc_index`.
Живі слоти зараз 1 і 2.

Відповідність за напругою і заявою оператора:

- лівий VESC ID=2 / Index=1 → node 2 → MAVLink слот 1 → `SERVO2_FUNCTION=73` ThrottleLeft
- правий VESC ID=1 / Index=2 → node 1 → MAVLink слот 2 → `SERVO3_FUNCTION=74` ThrottleRight

Бітовий розбір `esc.Status` за стандартним DSDL як і раніше дає node 1 `esc_index=4` і node 2 `esc_index=2`.
Це не збігається з живими слотами 1/2 і з картою Rover 4.7.2.
Розбіжність записана. Параметри через неї не змінювались.

### Duty через нативний протокол VESC CAN

Поточний режим за заявою оператора: UAVCAN and VESC = `CAN_MODE_VESC_UAVCAN` у firmware 7.01.
Нативний `CAN_PACKET_STATUS` містить duty.
Firmware 7.01 періодично шле native status лише при `CAN_MODE_VESC`.
У комбінованому режимі цей periodic native TX вимкнений.
У вікні native STATUS пакетів не було.

Тому фактичний duty через нативний протокол VESC CAN зараз недоступний.
Режим назад не змінювався.

Фактичний duty зараз доступний через UAVCAN `vesc.RTData` dtype 20601:
node 1 duty -0.000210, node 2 duty 0.000560.
Це вимір RTData, не PWM.
Повний drive acceptance цим зрізом не відкривався.

### Конфлікт UAVCAN і VESC CAN

У firmware 7.01 комбінований режим лишає UAVCAN TX.
Native RX обробляється лише якщо кадр не прийнятий як UAVCAN.
Періодичний native status TX у цьому режимі вимкнений.

У цьому вікні:

- видно лише UAVCAN ноди 1, 2 і 10
- native VESC пакетів немає
- обидва VESC шлють `esc.Status` і RTData
- Pixhawk як і раніше приймає ESC телеметрію

Спостереженого конфлікту кадрів у цьому вікні немає.
Теоретичний ризик лишається: якщо native пакети з'являться, їхній ID простір відрізняється від UAVCAN.
Режим не змінювався.

### Захисти після вікна

UTC 2026-12-14T12:54:45Z, той самий boot `3a16863c-1c07-436b-8b0e-2325415dd751`.
CAN_FORWARD повторно не вмикався.
`sudo -n` як і раніше FAIL. Exclusive/root не знадобився.

- HOLD mode 4 / DISARMED, heartbeat ARMED False
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, NRestarts 0
- `/dev/ttyACM0` вільний після зрізу
- залишкових `CAN_FRAME` зараз 0

Приватний доказ:
`C:\Users\user\Documents\UGV-Day43-secure-20261214\can\protect-now-after-id-check.txt`
SHA256 `5599a5c634afa1dddcfe69b381b3698c02714045e3fb877b14eda644cdb7ac05`.

## Залишкові блокери після CAN check

- GetNodeInfo node 2 у цьому вікні НЕДОСТУПНО.
- Бітовий `esc_index` з CAN не збігається з живими слотами 1/2.
- Native VESC duty path у режимі UAVCAN and VESC не спостерігався.
- `temp_motor_max` RTData має від'ємні значення і не є підтвердженою температурою двигуна.
- Повний drive acceptance і рух не відкривались.
- ARM, RELEASE, STOP RESET, рух лишаються забороненими.

## Наступна конкретна практична дія після CAN check

1. Не повертати CAN Mode на UAVCAN.
2. Не змінювати інші параметри без окремого допуску.
3. Не виконувати Pixhawk `PARAM_SET`.
4. Зафіксувати, що обидві ноди 1 і 2 тепер видні, обидва слоти 1 і 2 живі, duty RTData обох VESC знятий без команди руху.
5. Наступний практичний крок без руху: окремий допуск на подальше читання лімітів VESC / нейтрального duty, без ARM і без руху стіків.
6. Drive acceptance лише після окремих допусків.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## Drive setup completion

База цього кроку: `62bc21bf7e24324923829b76c3aa890b54ad4a54`.
CAN discovery, перевірки пульта і загальні аудити не повторювались.
CAN Mode не повертався.
Налаштування Pixhawk і VESC не змінювались.
ARM, RELEASE, STOP RESET і рух не виконувались.
Live install Owner/HMI не виконувався.

### RTData integration

Кандидат у репозиторії:
`DAY 43/drive_setup/vesc_rtdata.py`
`DAY 43/drive_setup/candidate/`

Owner читає `CAN_FRAME` на вже відкритому sole serial `/dev/ttyACM1`.
Другий serial owner не створюється. `/dev/ttyACM0` не відкривається кандидатом.
`vesc.RTData` dtype 20601 дає duty, RPM, `volt_in`, `curr_motor`, `curr_in`, `fault_code`.
Карта:
- лівий: `vesc_id=2`, Index 1, слот 1, SERVO2 ThrottleLeft
- правий: `vesc_id=1`, Index 2, слот 2, SERVO3 ThrottleRight

HMI кандидат показує ці поля на планшетній сторінці.
Локальний preview `http://127.0.0.1:8765/` показав лівий duty 0.000560 / 64.31 V і правий duty -0.000210 / 64.56 V з mock RTData.
Це перевірка кандидата, не live HMI.

Живий Owner зараз `vesc_rtdata` не публікує.
Живий `/api/telemetry` як і раніше має `esc_diagnostics` слотів 1/2, без duty.
Без live install і без допущеного `CAN_FORWARD` на Owner FD безперервний RTData у живому HMI відсутній.

`CAN_FORWARD` у кандидаті вмикається лише якщо є маркер
`/run/ugv-day43-vesc-rtdata/can-forward-admitted`
і збережені HOLD, DISARMED, STOP latch, inhibit.
Маркер зараз не створювався. `CAN_FORWARD` зараз не вмикався.

Тести: 9 OK.
`PWM` не є duty.

### Ліміти VESC

USB/VESC Tool зараз не підключений.
Pi USB: hub, MyMedia, Pixhawk6C. VESC USB немає.
Windows COM у попередньому зрізі порожній.
Наявний шлях читання лімітів: USB VESC Tool, коли оператор підключить USB кожного VESC і прочитає без запису.
UAVCAN `param.GetSet` у firmware є, але зараз не є відкритим інтерфейсом читання. Нове CAN вікно для лімітів не відкривалось.

| Параметр | Лівий VESC | Правий VESC |
| --- | --- | --- |
| Maximum Duty Cycle | НЕДОСТУПНО | НЕДОСТУПНО |
| Minimum Duty Cycle | НЕДОСТУПНО | НЕДОСТУПНО |
| Motor Current Max | НЕДОСТУПНО | НЕДОСТУПНО |
| Motor Current Max Brake | НЕДОСТУПНО | НЕДОСТУПНО |
| Battery Current Max | НЕДОСТУПНО | НЕДОСТУПНО |
| Battery Regen Current | НЕДОСТУПНО | НЕДОСТУПНО |
| Absolute Maximum Current | НЕДОСТУПНО | НЕДОСТУПНО |
| Timeout | НЕДОСТУПНО | НЕДОСТУПНО |
| Timeout Brake Current | НЕДОСТУПНО | НЕДОСТУПНО |

Звірка лімітів з фактичними значеннями неможлива, доки USB читання немає.
Програмний ліміт команди Owner `DUTY_LIMIT=0.02` не є лімітом конфігурації VESC.

### Розбіжність esc_index

Причина: попередній спостерігач читав невирівняний хвіст `esc.Status` як LSB-first.
Байт-вирівняні поля voltage/current/temperature збігалися.
Хвіст `int18 rpm` + `uint7 power_rating_pct` + `uint5 esc_index` libcanard читає інакше.

Ті самі захоплені blob:
- node 2: LSB `esc_index=2`, libcanard `esc_index=1`, voltage 64.3125 V
- node 1: LSB `esc_index=4`, libcanard `esc_index=2`, voltage 64.5625 V

Живі слоти Pixhawk зараз:
- слот 1 = 64.31 V = лівий Index 1
- слот 2 = 64.56 V = правий Index 2

Rover 4.7.2 `handle_ESC_status` кладе телеметрію в `msg.esc_index + ESC_OF`.
Libcanard-розбір збігається з живими слотами і заявою оператора.
Програмне виправлення: карта Owner/HMI бере libcanard `esc_index`, `vesc_id` RTData і живі слоти 1/2.
Зміна Pixhawk або VESC для цієї розбіжності не потрібна і не виконувалась.

### Процедура першого контрольованого пуску моторів

Статус: підготовлено. Не виконувалось.
ARM, RELEASE, STOP RESET, рух цим текстом не відкриваються.

Передумови, усі обов'язкові:
- окремий допуск оператора на цей пуск
- live RTData уже видно в Owner/HMI
- ліміти VESC прочитані або явно лишаються блокером
- платформа закріплена, колеса вільні від контакту або зафіксовані за рішенням оператора
- гальма затиснуті до окремого кроку
- фізичний STOP досяжний
- оператор присутній
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі, правий стік у нейтралі
- HOLD / DISARMED, STOP latch, inhibit, APPLY 999/999
- `--first-motion-traction` вимкнений до окремого допуску
- PWM не використовується як duty

Порядок після окремого допуску:
1. Коротко підтвердити HOLD/DISARMED, STOP, inhibit, APPLY, TX OFF, `movement_allowed=false`.
2. Зняти RTData обох VESC: duty біля нуля, RPM 0, струми 0, fault 0.
3. Підтвердити відповідність: лівий node 2 / Index 1 / SERVO2; правий node 1 / Index 2 / SERVO3.
4. Лише після окремого допуску ARM і окремого допуску руху дати коротку команду в межах фактичного duty ±0.02.
5. Під час команди читати RTData duty обох VESC. Якщо |duty| > 0.02 або fault ≠ 0 — негайно STOP.
6. Підтвердити аварійне відсікання активної тяги: фізичний STOP або програмний STOP latch мають зняти команду; RTData duty має повернутись до нуля; RPM має стати 0; auto-resume заборонений.
7. Після відсікання лишити HOLD/DISARMED. RELEASE і повторний рух не робити без нового допуску.

Ця процедура зараз не запускалась.

### Live admission

Статус: `BLOCKED_WAITING_LIVE_ADMISSION`.

Точний текст допуску на live install і безперервний RTData:

```
Допускаю live install кандидата DAY43 RTData в існуючий Owner/HMI.
Не допускаю другого serial owner.
Owner лишається єдиним власником /dev/ttyACM1.
Не допускаю відкриття /dev/ttyACM0 як другого власника.
Після install допускаю маркер /run/ugv-day43-vesc-rtdata/can-forward-admitted
лише на поточному boot, щоб Owner на своєму FD увімкнув CAN_FORWARD bus 1.
CAN Mode VESC не змінювати.
Pixhawk PARAM_SET не допускаю.
Налаштування VESC не змінювати.
ARM, RELEASE, STOP RESET, рух не допускаю.
Платформа закріплена. Гальма затиснуті. Фізичний STOP досяжний.
Оператор присутній. SA вгору, SB вгору, SC вгору, SD вгору.
Лівий стік у нейтралі. Правий стік у нейтралі.
```

Точний текст допуску на читання лімітів через USB:

```
Допускаю read-only читання лімітів обох VESC через USB/VESC Tool.
Запис параметрів VESC не допускаю.
CAN Mode не змінювати.
ARM, RELEASE, STOP RESET, рух не допускаю.
```

### Захисти на цьому кроці

UTC 2026-12-14T13:00:52Z, boot `3a16863c-1c07-436b-8b0e-2325415dd751`.
HOLD mode 4 / DISARMED.
STOP latch true, `reset_available=false`.
inhibit YES.
APPLY 999/999 FRESH, `brake_release=HOLD`.
ExternalNav TX OFF, sent 0.
`movement_allowed=false`, `drive_control_activated=false`.
Owner PID 962 тримає `/dev/ttyACM1`. `/dev/ttyACM0` вільний.
Live HMI ще без `vesc_rtdata`.

## Залишкові блокери після drive setup

- Live install Owner/HMI не допущений.
- Безперервний RTData у живому HMI ще немає.
- Ліміти обох VESC НЕДОСТУПНО, доки немає USB читання.
- Перший контрольований пуск не допущений і не виконувався.
- ARM, RELEASE, STOP RESET, рух лишаються забороненими.

## Наступна конкретна практична дія після drive setup

1. Не повертати CAN Mode.
2. Не змінювати налаштування без окремого допуску.
3. Оператор дає текст live admission вище, якщо install і CAN_FORWARD на Owner FD дозволені.
4. Окремо оператор дає USB read-only допуск і сам читає ліміти обох VESC.
5. Перший пуск моторів лише після цих допусків і окремого допуску ARM/руху.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Live install RTData: зупинка через sudo -n

Оператор допустив live install кандидата DAY43 RTData і маркер
`/run/ugv-day43-vesc-rtdata/can-forward-admitted`.
Окремо допущено read-only читання лімітів через USB/VESC Tool.

Фізичне підтвердження оператора на цьому кроці:
платформа закріплена, гальма затиснуті, фізичний STOP досяжний, оператор присутній,
SA вгору, SB вгору, SC вгору, SD вгору, лівий стік у нейтралі, правий стік у нейтралі.

Свіжий зріз UTC 2026-12-14T13:02:40Z.
Boot повторно прочитаний: `3a16863c-1c07-436b-8b0e-2325415dd751`.

Захисти:
- HOLD mode 4 / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `drive_control_activated=false`
- Owner PID 962, NRestarts 0
- `/dev/ttyACM1` тримає лише PID 962
- `/dev/ttyACM0` вільний і не відкривався

`sudo -n true` = FAIL. Пароль потрібен.
Live payload файли root:root 0644, для `ugvs2` не записувані.
`/run` для `ugvs2` не записуваний.
Тому backup root-файлів, копіювання кандидата, створення `/run` маркера і restart Owner/HMI не виконувались.
Обхід `sudo` не робився.

Install не виконано.
Маркер не створено.
`CAN_FORWARD` на Owner FD не вмикався.
Живий `/api/telemetry` як і раніше без `vesc_rtdata`.
Живі слоти ESC: слот 1 = 64.25 V, слот 2 = 64.56 V.

Ліміти VESC:
USB зараз не підключений.
Pi USB: hub, MyMedia, Pixhawk6C. VESC USB немає.
Windows COM список порожній.
Статус лімітів: `USB_NOT_CONNECTED` / `NEED_OPERATOR_USB_CONNECT`.
Значення лімітів не вигадувались.
Це пауза читання лімітів, не відмова оператора.

Перший пуск моторів не виконувався.
CAN Mode не змінювався і не повертався.
Pixhawk `PARAM_SET` не виконувався.
VESC settings не записувались.
ARM, RELEASE, STOP RESET, рух не виконувались.
CAN discovery, перевірки пульта і загальні аудити не повторювались.

## Залишкові блокери після зупинки sudo

- Оператор має виконати `sudo -v` на Pi, після чого `sudo -n` має знову проходити.
- Live install кандидата ще не виконано.
- Маркер `/run/ugv-day43-vesc-rtdata/can-forward-admitted` ще не створено.
- Живий RTData в Owner/HMI ще відсутній.
- Ліміти обох VESC: `NEED_OPERATOR_USB_CONNECT`.
- Перший пуск моторів не допущений до виконання і не запускався.

## Наступна конкретна практична дія після зупинки sudo

1. Оператор на Pi виконує `sudo -v`.
2. Після успішного `sudo -n` агент повторює допущений live install, backup, маркер і HOLD-only restart.
3. Оператор підключає USB VESC, коли буде готовий до read-only читання лімітів. Агент кабелі не підключає.
4. Перший пуск моторів лишається NOT RUN до окремого допуску ARM/руху.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Live install RTData після відновлення sudo

Попередня зупинка `sudo -n FAIL` більше не діє.
На зрізі UTC 2026-12-14T13:06:07Z `sudo -n true` = PASS.
Boot лишився `3a16863c-1c07-436b-8b0e-2325415dd751`.

Допущений live install виконано.
Backup: `/var/lib/ugv-day43-vesc-rtdata/backup-20261214T130822Z`.
Маркер `/run/ugv-day43-vesc-rtdata/can-forward-admitted` створено на цьому boot.
Owner restart HOLD-only виконано. `start_hold_only.py` не змінювався.
Живий HMI, який реально обслуговує gunicorn, знаходиться в
`/opt/ugv-disarm/package/auth/web_hmi/`, не в payload/frontend.
Туди встановлено RTData поля без заміни панелі гальм.

Після install:
- Owner PID 126705, єдиний власник `/dev/ttyACM1`
- `/dev/ttyACM0` вільний і не відкривався
- HOLD / DISARMED, STOP latch, inhibit, APPLY 999/999, TX OFF
- `movement_allowed=false`
- Owner `/api/telemetry` має `vesc_rtdata`
- лівий: FRESH, `vesc_id=2`, duty 0.000523, RPM 0, 64.25 V, струми 0, fault 0
- правий: FRESH, `vesc_id=1`, duty -0.000114, RPM 0, 64.5625 V, струми 0, fault 0
- HMI файли містять поля RTData; без входу сторінка показує login
- USB VESC не підключався

Перший пуск моторів не виконувався.

## Можливість читання повної конфігурації VESC через Pixhawk CAN

Це технічна перевірка. Живе читання `COMM_GET_MCCONF` / `COMM_GET_APPCONF` не запускалось.
CAN discovery, перевірки пульта і загальні аудити не повторювались.
USB VESC не підключався. Агент кабелі не підключає.
Оператор сказав, що USB зараз не буде підключений.

Шлях, що перевірявся:
Raspberry Pi → MAVLink → Pixhawk → CAN → VESC.

Намір пізнішої реалізації: той самий Owner FD `/dev/ttyACM1`.
Другий serial owner не створюється. `/dev/ttyACM0` як другий власник не відкривається.

### Rover 4.7.2

Джерела Rover-4.7.2:
`libraries/GCS_MAVLink/GCS_Common.cpp`
`libraries/AP_CANManager/AP_MAVLinkCAN.cpp`
`libraries/AP_CANManager/AP_CANManager_config.h`
`libraries/AP_HAL/CANIface.h`

`AP_MAVLINKCAN_ENABLED = HAL_CANMANAGER_ENABLED && HAL_GCS_ENABLED`.
На цій машині CAN1 уже працює: `CAN_P1_DRIVER=1`, `CAN_D1_PROTOCOL=1`.
Раніше на цьому boot `MAV_CMD_CAN_FORWARD` bus 1 уже давав `COMMAND_ACK` result 0 і потік `CAN_FRAME`.
Це вже спостережений факт. Нове discovery вікно не відкривалось.

`MAV_CMD_CAN_FORWARD` = 32000.
`GCS_MAVLINK::handle_can_forward` викликає `AP_MAVLinkCAN::handle_can_forward`.
Після успіху Pixhawk реєструє callback і шле прийняті кадри шини як `CAN_FRAME` / `CANFD_FRAME` тому GCS, який увімкнув forwarding.
Якщо `MAV_CMD_CAN_FORWARD` не повторюється, forwarding зупиняється через 5 s.

Вхідний `CAN_FRAME` від GCS обробляє `AP_MAVLinkCAN::_handle_can_frame`.
Кадр ставиться в буфер і відправляється на шину через `hal.can[bus]->send(..., IsForwardedFrame)`.
Для TX `CAN_FRAME` окремий PARAM_SET не потрібен.
Щоб відповідь VESC повернулась у MAVLink, `CAN_FORWARD` має лишатись увімкненим.

`CANFrame` використовує extended ID: `FlagEFF = 1 << 31`.
Native VESC CAN використовує extended ID. Пізніша реалізація має ставити цей прапорець.

Поточний Owner уже вміє писати в свій serial FD і вже тримає `CAN_FORWARD` bus 1 через маркер RTData.
Тому пізніше читання конфігурації може йти через Owner FD без другого serial owner.

### VESC firmware 7.1 / 7.01

Джерела commit `65d0f3ff770d`:
`comm/commands.c`, `comm/comm_can.c`, `confgenerator.c`, `comm/packet.h`, `datatypes.h`.

Поточний режим за заявою оператора: UAVCAN and VESC = `CAN_MODE_VESC_UAVCAN`.
У цьому режимі `comm_can` спочатку віддає кадр у `canard_process_frame`.
Якщо кадр не UAVCAN, викликається `process_frame_vesc` і далі `decode_msg`.
Отже native VESC CAN команди в поточному комбінованому режимі обробляються.

Якби режим був лише `CAN_MODE_UAVCAN`, `cancom_process_thread` робив би `continue` і native команди не оброблялись би.
Зараз CAN Mode не змінюється і не повертається.

`COMM_GET_MCCONF` = 14.
`COMM_GET_APPCONF` = 17.
Обидві команди є read-only: firmware копіює поточну конфігурацію і відправляє serialized blob.
`COMM_SET_MCCONF` = 13 і `COMM_SET_APPCONF` = 16 є записом і для пізнішого читання заборонені.

Запит `COMM_GET_MCCONF` або `COMM_GET_APPCONF` має довжину 1 байт.
Він вміщується в `CAN_PACKET_PROCESS_SHORT_BUFFER`.
При `send=0` VESC викликає `commands_process_packet(..., send_packet_wrapper)`.
`send_packet_wrapper` відправляє відповідь на `rx_buffer_last_id`.

Відповідь довша за 6 байт, тому йде long buffer:
`CAN_PACKET_FILL_RX_BUFFER`, за потреби `CAN_PACKET_FILL_RX_BUFFER_LONG`, потім `CAN_PACKET_PROCESS_RX_BUFFER`.
`PACKET_MAX_PL_LEN` = 512.
`RX_BUFFER_SIZE` = `PACKET_MAX_PL_LEN`.

Оцінка serialized розміру firmware 7.01:
- mcconf: 488 байт, відповідь з packet id 489 байт
- appconf: 284 байти, відповідь з packet id 285 байт
Обидві відповіді вміщуються в 512 байт і потребують збирання багатокадрової CAN відповіді.

Повна конфігурація VESC Tool для цього firmware = mcconf + appconf.
У цих blob уже є раніше потрібні ліміти:
`l_min_duty`, `l_max_duty`, `l_current_max`, `l_current_min`,
`l_in_current_max`, `l_in_current_min`, `l_abs_current_max`,
`timeout_msec`, `timeout_brake_current`, а також `controller_id`, `can_mode`, `uavcan_esc_index`.

Лівий ID=2 і правий ID=1 є допустимими адресами native VESC CAN.
Обидва контролери вже видні на CAN через Pixhawk.

### Висновок можливості

Повну конфігурацію обох VESC технічно можна прочитати наявним шляхом
Pi → MAVLink → Pixhawk → CAN → VESC
без USB, без зміни CAN Mode і без другого serial owner.

USB для цього читання не обов'язковий.
USB лишається запасним шляхом лише якщо пізніше виявиться, що CAN читання технічно неможливе.
Зараз такої технічної неможливості джерела не показують.

Живе читання зараз не виконувалось.
Окремого допуску саме на цей CAN шлях ще немає.

### Точний текст допуску на пізніше read-only читання

```
Допускаю read-only читання повної конфігурації обох VESC через наявний шлях:
Raspberry Pi → MAVLink Owner FD /dev/ttyACM1 → Pixhawk → CAN1 → VESC.
Не допускаю другого serial owner.
Owner лишається єдиним власником /dev/ttyACM1.
Не допускаю відкриття /dev/ttyACM0 як другого власника.
Допускаю лише read-only команди COMM_GET_MCCONF і COMM_GET_APPCONF
через MAVLink CAN_FRAME при вже наявному CAN_FORWARD bus 1 на Owner FD.
Не допускаю COMM_SET_MCCONF, COMM_SET_APPCONF і будь-який запис конфігурації VESC.
Не допускаю motor control CAN команди SET_DUTY, SET_CURRENT, SET_CURRENT_BRAKE, SET_RPM, SET_POS.
CAN Mode VESC не змінювати і не повертати.
Pixhawk PARAM_SET не допускаю.
USB VESC не підключати.
ARM, RELEASE, STOP RESET, рух не допускаю.
Платформа закріплена. Гальма затиснуті. Фізичний STOP досяжний.
Оператор присутній. SA вгору, SB вгору, SC вгору, SD вгору.
Лівий стік у нейтралі. Правий стік у нейтралі.
```

## Залишкові блокери після перевірки CAN config path

- Окремий допуск на live read-only читання конфігурації через Owner FD ще не даний.
- Живі значення mcconf/appconf обох VESC ще НЕДОСТУПНО, бо читання не запускалось.
- USB зараз не підключений і для цього CAN шляху не обов'язковий.
- Перший пуск моторів лишається NOT RUN.

## Наступна конкретна практична дія

1. Не виконувати live читання конфігурації, доки оператор не дасть текст допуску вище.
2. Не підключати USB.
3. Не повторювати CAN discovery.
4. Після окремого допуску читати лише `COMM_GET_MCCONF` і `COMM_GET_APPCONF` через Owner FD.
5. Перший пуск моторів лишається NOT RUN до окремого допуску ARM/руху.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## Read-only читання конфігурації обох VESC через Owner FD

Оператор допустив read-only читання повної конфігурації обох VESC через
Pi → MAVLink Owner FD `/dev/ttyACM1` → Pixhawk → CAN1 → VESC.

Фізичне підтвердження:
платформа закріплена, гальма затиснуті, фізичний STOP досяжний, оператор присутній,
SA вгору, SB вгору, SC вгору, SD вгору, лівий стік у нейтралі, правий стік у нейтралі.

Свіжий зріз перед читанням: UTC 2026-12-14T13:12:01Z.
Boot: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.

Захисти перед читанням:
HOLD / DISARMED, STOP latch, inhibit, APPLY 999/999, TX OFF, `movement_allowed=false`.
Owner PID 126705 єдиний власник `/dev/ttyACM1`. `/dev/ttyACM0` вільний і не відкривався.
USB VESC не підключений.

Читання виконано лише командами `COMM_GET_MCCONF` і `COMM_GET_APPCONF`.
Owner лишався єдиним serial owner і сам надсилав `CAN_FRAME` зі свого FD.
`CAN_FORWARD` bus 1 лишався на Owner FD.
`CAN_FRAME.bus=0` = HAL CAN1.
Відповіді зібрані з long buffer і перевірені CRC16.

Перша спроба дала appconf OK і mcconf `LENGTH_MISMATCH`.
Причина: walker пропустив поле `m_fault_stop_time_ms` типу int32.
Значення mcconf з тієї спроби не використовувались.
Після виправлення walker повторне read-only читання дало `status=OK` для обох VESC.

Надіслані COMM id: лише 14 і 17.
`motor_commands_sent=0`.
`write_commands_sent=0`.

### Лівий VESC ID=2

| Параметр | Значення |
| --- | --- |
| Maximum Duty Cycle | 0.95 |
| Minimum Duty Cycle | 0.005 |
| Motor Current Max | 200.0 A |
| Motor Current Max Brake | -50.0 A |
| Battery Current Max | 55.0 A |
| Battery Regen Current | -5.0 A |
| Absolute Maximum Current | 270.0 A |
| Timeout | 1000 ms |
| Timeout Brake Current | 0.0 A |
| VESC ID | 2 |
| CAN Mode | 4 = `CAN_MODE_VESC_UAVCAN` |
| ESC Index | 1 |

### Правий VESC ID=1

| Параметр | Значення |
| --- | --- |
| Maximum Duty Cycle | 0.95 |
| Minimum Duty Cycle | 0.005 |
| Motor Current Max | 200.0 A |
| Motor Current Max Brake | -50.0 A |
| Battery Current Max | 55.0 A |
| Battery Regen Current | -5.0 A |
| Absolute Maximum Current | 270.0 A |
| Timeout | 1000 ms |
| Timeout Brake Current | 0.0 A |
| VESC ID | 1 |
| CAN Mode | 4 = `CAN_MODE_VESC_UAVCAN` |
| ESC Index | 2 |

Жодне поле з цього списку не було НЕДОСТУПНО після успішного читання.
Налаштування не записувались.

### Звірка лімітів

Проєктний ліміт команди лишається duty ±0.02.
Програмний `DUTY_LIMIT=0.02` не є лімітом конфігурації VESC.
PWM не є duty VESC.

Фактичні VESC duty limits:
- Maximum Duty Cycle = 0.95 на обох контролерах
- Minimum Duty Cycle = 0.005 на обох контролерах

Конфігурація VESC не обмежує duty до ±0.02.
Maximum Duty Cycle 0.95 ширший за проєктний ±0.02.
Minimum Duty Cycle 0.005 є порогом VESC, не проєктним clamp ±0.02.
Перший пуск, якщо колись буде окремо допущений, має лишатись у програмному ±0.02.
VESC max duty 0.95 не дозволяє збільшувати команду.

Живий RTData після успішного читання, UTC 2026-12-14T13:15:27Z:
- лівий ID=2: duty 0.0004916191101074219, 64.25 V, RPM 0.0, FRESH
- правий ID=1: duty -0.0002224445343017578, 64.5 V, RPM -0.0, FRESH
Ці duty спокою входять у ±0.02. Це спостереження нейтралі без команди руху.
Командний duty під час пуску лишається невиміряним, бо перший пуск NOT RUN.
Fault RTData у цьому зрізі = None, тому fault після читання = НЕДОСТУПНО.

Проєктні документи DAY42/DAY43 вимагають читати timeout VESC і не задають окреме числове значення timeout.
Фактичний Timeout = 1000 ms на обох VESC.
Це збігається з попередньою заявою оператора USB/VESC Tool.
Timeout Brake Current = 0.0 A на обох VESC.
CAN Mode 4 підтверджує UAVCAN and VESC.
ID і ESC Index збігаються з картою: лівий 2 / Index 1, правий 1 / Index 2.

Запис лімітів не виконувався.

### Захисти після читання

Одразу після успішного читання Owner PID 130926, HOLD/DISARMED, STOP, inhibit, APPLY 999/999, TX OFF, `movement_allowed=false`, `/dev/ttyACM0` вільний, `/dev/ttyACM1` лише Owner.

Свіжий повторний зріз UTC 2026-12-14T13:15:27Z:
- той самий boot `3a16863c-1c07-436b-8b0e-2325415dd751`
- `sudo -n true` = PASS
- HOLD / DISARMED
- STOP latch, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`
- `drive_control_activated=false`
- Owner PID 130926 єдиний власник `/dev/ttyACM1`
- `/dev/ttyACM0` вільний і не відкривався
- CAN_FORWARD marker і conf-read marker присутні
- RTData обох VESC FRESH
- USB: hub, MyMedia, Pixhawk6C. VESC USB немає
- результат читання лишається `OK`
- `motor_commands_sent=0`
- `write_commands_sent=0`
- надіслані COMM лише `(2,14)`, `(2,17)`, `(1,14)`, `(1,17)`

Перший пуск моторів не виконувався.
ARM, RELEASE, STOP RESET, рух не виконувались.
CAN Mode не змінювався і не повертався.
Pixhawk `PARAM_SET` не виконувався.
USB VESC не підключався.
CAN discovery не повторювалось.

## Залишкові блокери після читання конфігурації

- Перший пуск моторів не допущений і не запускався.
- VESC Maximum Duty Cycle 0.95 не є проєктним лімітом ±0.02.
- Командний duty під час пуску ще не виміряний, бо пуск NOT RUN.
- Рух і ARM лишаються заборонені.

## Наступна конкретна практична дія

1. Не запускати мотори.
2. Не змінювати VESC і Pixhawk параметри.
3. Перший пуск лише після окремого допуску ARM і окремого допуску руху.
4. Навіть тоді команда має лишатись у межах програмного duty ±0.02.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Підготовка першого практичного пуску

База цього кроку: `753e99aa8ff46e992c34038e6b7b7f6d9986cca4`.
Повне читання конфігурації VESC не повторювалось.
Перевірки пульта, CAN discovery, загальні аудити, 5MIN USB і 35MIN HOLD не повторювались.
Мотори не запускались. ARM і RELEASE не виконувались автоматично.
Параметри VESC і Pixhawk не змінювались.
Фізичний STOP не натискався.

Свіжий зріз підготовки: UTC 2026-12-14T13:19:34Z.
Boot: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.

### Production Owner/HMI телеметрія

Живий Owner уже публікує RTData обох VESC. Новий live install не знадобився.
Другий serial owner не створювався. `/dev/ttyACM0` не відкривався.
Owner PID 130926 єдиний власник `/dev/ttyACM1`.
`--first-motion-traction` у cmdline відсутній.
`/var/lib/ugv-day42-first-motion` відсутній.

Owner `/api/telemetry` `vesc_rtdata`:
- source `vesc.RTData`, `sole_serial_owner=true`, `second_serial_owner=false`, `rtdata_count=29731`
- лівий: FRESH, `vesc_id=2`, Index 1, слот 1, SERVO2, ThrottleLeft, duty 0.0003180503845214844, RPM 0.0, 64.25 V, motor current 0.0 A, battery current 0.0 A, fault 0, age 0.008 s
- правий: FRESH, `vesc_id=1`, Index 2, слот 2, SERVO3, ThrottleRight, duty -7.325410842895508e-05, RPM -0.0, 64.5 V, motor current 0.0 A, battery current 0.0 A, fault 0, age 0.009 s
- `pwm_is_duty=false`

Живий HMI:
- gunicorn `/opt/ugv-disarm/package/auth`, PID 126712
- диск `index.html`, `app.js`, `telemetry_bridge.py` містять поля RTData
- без входу `/` показує login
- без входу `/api/telemetry` = 401, «Потрібен вхід.»
- відображені живі числа HMI без входу = НЕДОСТУПНО
- після входу сторінка читає `vesc_rtdata` з Owner

Інтеграція production Owner завершена. HMI файли встановлені. Новий допуск на install не потрібен.

### Адресація команд лівого і правого приводів

Наявні докази, без моторних команд:

| Сторона | VESC ID | UAVCAN ESC Index | Pixhawk слот | SERVO | Function |
| --- | --- | --- | --- | --- | --- |
| Лівий | 2 | 1 | 1 | SERVO2 | ThrottleLeft |
| Правий | 1 | 2 | 2 | SERVO3 | ThrottleRight |

Rover 4.7.2: `RawCommand.cmd[k]` береться з servo channel k.
VESC 7.01 слухає `cmd.data[uavcan_esc_index]`.
`SERVO1_FUNCTION=74` теж ThrottleRight, але правий Index=2 відповідає `SERVO3`, не `SERVO1`.
Owner карта `DRIVE_MAP` збігається з живим RTData цього зрізу.
Моторні команди не надсилались.

### Як утримати фактичний duty в межах ±0.02

Відомі факти:
- Raw Throttle Mode за попередньою заявою оператора = Current Control
- уже прочитаний Maximum Duty Cycle = 0.95 на обох VESC
- Minimum Duty Cycle = 0.005
- програмний `DUTY_LIMIT=0.02` і milliduty ±200 обмежують лише команду Owner
- `ugv_auto_traction.lua` передає milliduty/10000 у `vehicle:set_steering_and_throttle(0, duty)`
- Rover throttle не є виміряним VESC duty
- `MOT_THR_MAX=5` є 5 % native MANUAL після ARM і не є VESC duty ±0.02
- PWM не є duty VESC
- live first-motion path зараз вимкнений

Переважний метод без запису VESC:
1. Командний шлях з clamp ±0.02.
2. Під час команди читати RTData duty обох VESC.
3. Якщо |duty| > 0.02 або fault ≠ 0 — негайно STOP.
4. Native MANUAL і стіки для першого пуску не використовувати.

Цей метод спостерігає фактичний duty і відсікає команду після перевищення.
Він не є апаратною гарантією, що Current Control при Maximum Duty Cycle 0.95 не підніме duty вище 0.02 до реакції STOP.
Жорстка гарантія фактичного duty потребує зниження Maximum Duty Cycle VESC до 0.02 на обох контролерах.
Цей запис зараз не виконувався.

### Звірка струмів і regen

Уже прочитані ліміти обох VESC однакові:
- Motor Current Max = 200.0 A
- Motor Current Max Brake = -50.0 A
- Battery Current Max = 55.0 A
- Battery Regen Current = -5.0 A
- Absolute Maximum Current = 270.0 A

Наявні факти VESC:
- GetNodeInfo node 1: `org.vesc.FSESC_75_200_ALU`
- Motor Current Max 200.0 A збігається з числом 200 у назві контролера
- Absolute Maximum Current 270.0 A вище Motor Current Max 200.0 A
- жива напруга RTData зараз 64.25 V і 64.5 V
- число 75 у назві контролера є позначенням моделі, не окремим виміром ліміту батареї

Наявні факти батареї і BMS у проєктних документах:
- ємність батареї = НЕДОСТУПНО
- максимальний струм розряду батареї = НЕДОСТУПНО
- максимальний струм заряду / regen батареї = НЕДОСТУПНО
- рейтинг BMS = НЕДОСТУПНО
- Pixhawk `BATTERY_STATUS` / `SYS_STATUS` є станом FC, не рейтингом батареї VESC

Живий RTData спокою: battery current 0.0 A і motor current 0.0 A на обох VESC.
Два контролери разом мають Battery Current Max 55.0 + 55.0 = 110.0 A.
Чи вміщує батарея або BMS 55.0 A на контролер або 110.0 A разом = НЕДОСТУПНО.
Чи вміщує батарея regen -5.0 A на контролер = НЕДОСТУПНО.
Ліміти не змінювались.

### Готовність аварійного відсікання тяги і фізичних гальм

Наявні докази цього boot, без натискання фізичного STOP:
- HOLD / DISARMED
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- `movement_allowed=false`, `motion_permitted=false`, `drive_control_activated=false`
- persist `/var/lib/ugv-day42-stop-cutoff/install-record`: `STOP_CUTOFF_INSTALLED`, `wire=UGVSTOPC1`, `cutoff_live_tx=1`, `motion=BLOCKED`, `traction=BLOCKED`, `auto_resume=0`
- persist readiness: `CUTOFF_INSTALLED_READY`, `live_motion=BLOCKED`
- `traction_readiness.ready=false`, reason `BRAKE_HOLD_ONLY`
- `native_elrs_interlock=UNVERIFIED`
- `physical_drive_interlocked=false`
- blocking: `NATIVE_ELRS_INTERLOCK_UNVERIFIED`, `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED`, `TRUSTED_STATIONARY_HOLD_EVIDENCE_UNAVAILABLE`, `BRAKE_HOLD_ONLY`
- GPIO17 FRONT = RELEASED. Фізичний STOP не натиснутий і не натискався
- PWM 999/999 є командою APPLY, не механічним доказом затискання
- фізичне затискання гальм підтверджує лише оператор
- попереднє фізичне підтвердження цього boot стосувалось читання конфігурації, не першого пуску

Програмне відсікання встановлене і зараз тримає тягу закритою.
Фізична готовність гальм і досяжність STOP для першого пуску потребують свіжого підтвердження оператора.

### Процедура першого контрольованого пуску

Статус: підготовлено. NOT RUN.
ARM, RELEASE, STOP RESET, рух цим текстом не відкриваються.

Передумови, усі обов'язкові:
- свіже фізичне підтвердження оператора
- окремий допуск на цей пуск
- live RTData FRESH обох VESC
- лівий ID=2 / Index=1 / SERVO2 ThrottleLeft
- правий ID=1 / Index=2 / SERVO3 ThrottleRight
- HOLD / DISARMED до окремого ARM
- STOP latch, inhibit, APPLY 999/999
- `--first-motion-traction` вимкнений до окремого допуску цього шляху
- гальма лишаються затиснутими, доки немає окремого RELEASE
- SA вгору, SB вгору, SC вгору, SD вгору
- лівий стік у нейтралі, правий стік у нейтралі
- native MANUAL і стіки не є шляхом першого пуску
- PWM не є duty

Порядок після окремого допуску:
1. Короткий read-only зріз: HOLD/DISARMED, STOP, inhibit, APPLY, TX OFF, `movement_allowed=false`, RTData FRESH.
2. Зняти duty, RPM, motor current, battery current, fault обох VESC без команди.
3. Підтвердити нульову команду: duty біля нуля, RPM 0, струми 0, fault 0.
4. Лише після окремого ARM і окремого допуску команди дати коротку команду не вище програмного ±0.02 через production clamp, не через стіки.
5. Під час команди читати RTData duty, RPM і струми обох VESC.
6. Якщо |duty| > 0.02, fault ≠ 0, або струм росте без очікуваного обмеження — негайно STOP.
7. Підтвердити відсікання: команда 0, RTData duty до нуля, RPM 0, струми до нуля, auto-resume немає.
8. Лишити HOLD/DISARMED. RELEASE і повторний рух не робити без нового допуску.

Ця процедура зараз не запускалась.

### Точний текст свіжого фізичного підтвердження

Мовчання не є згодою. Без цього тексту перший пуск не готується далі як допущений.

```
Підтверджую перед першим контрольованим пуском:
платформа закріплена.
Обидва гальма фізично затиснуті.
Колеса не зрушили.
Фізичний STOP досяжний.
Фізичний STOP зараз не натискати.
Оператор присутній.
SA вгору, SB вгору, SC вгору, SD вгору.
Лівий стік у нейтралі. Правий стік у нейтралі.
Це підтвердження не є допуском ARM, RELEASE, STOP RESET або руху.
```

### Точний текст допуску наступного практичного етапу

```
Допускаю підготовлений перший контрольований пуск обох приводів лише після цього тексту.
Не допускаю автоматичний ARM і автоматичний RELEASE.
ARM допускаю лише окремою явною командою після цього допуску.
RELEASE гальм цим текстом не допускаю. Гальма лишаються затиснутими.
Не допускаю native MANUAL і рух стіків як команду тяги.
Допускаю коротку команду лише через production clamp не вище ±0.02.
Під час команди читати RTData duty, RPM, motor current і battery current обох VESC.
Якщо |duty| > 0.02 або fault ≠ 0 — негайно STOP.
Не допускаю запис налаштувань VESC.
Не допускаю зниження Maximum Duty Cycle цим текстом.
Не допускаю Pixhawk PARAM_SET.
CAN Mode не змінювати.
USB VESC не підключати.
Другий serial owner не допускаю.
Owner лишається єдиним власником /dev/ttyACM1.
Не допускаю відкриття /dev/ttyACM0 як другого власника.
STOP RESET не допускаю.
Після короткої команди лишити HOLD/DISARMED.
Повторний рух без нового допуску не допускаю.
Платформа закріплена. Гальма затиснуті. Фізичний STOP досяжний.
Оператор присутній. SA вгору, SB вгору, SC вгору, SD вгору.
Лівий стік у нейтралі. Правий стік у нейтралі.
```

### Точний текст допуску, якщо потрібна жорстка гарантія duty через VESC

Цей запис зараз не виконувався.

```
Допускаю запис Maximum Duty Cycle = 0.02 на лівому VESC ID=2 і правому VESC ID=1.
Інші налаштування VESC не змінювати.
CAN Mode не змінювати.
Pixhawk PARAM_SET не допускаю.
ARM, RELEASE, STOP RESET, рух не допускаю.
Платформа закріплена. Гальма затиснуті. Фізичний STOP досяжний.
Оператор присутній. SA вгору, SB вгору, SC вгору, SD вгору.
Лівий стік у нейтралі. Правий стік у нейтралі.
```

## Залишкові блокери перед першим пуском

- Немає свіжого фізичного підтвердження саме для першого пуску.
- Немає окремого допуску ARM і окремого допуску команди.
- `--first-motion-traction` вимкнений. Live first-motion path відсутній.
- `BRAKE_HOLD_ONLY`. RELEASE не допущений.
- `physical_drive_interlocked=false`.
- `native_elrs_interlock=UNVERIFIED`.
- Command clamp + RTData observation не є апаратною гарантією duty при Current Control і Maximum Duty Cycle 0.95.
- Рейтинги батареї і BMS = НЕДОСТУПНО.
- Командний duty, RPM і струми під час пуску ще не виміряні.
- Перший пуск NOT RUN.

## Наступна конкретна практична дія

1. Не запускати мотори.
2. Не виконувати ARM і RELEASE.
3. Отримати свіже фізичне підтвердження текстом вище.
4. Отримати окремий допуск наступного етапу текстом вище.
5. Якщо оператор вимагає жорстку гарантію duty, окремо допустити запис Maximum Duty Cycle 0.02. Без цього тексту запис не робити.
6. Перший пуск лишається NOT RUN, доки ці тексти не отримані.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Підтвердження оператора і перевірка live command path

База цього кроку: `e0012bf1e7e24f25f73560be3445f1ee3c4cb120`.
ARM, RELEASE, STOP RESET, рух і моторні команди не виконувались.
`--first-motion-traction` не вмикався.
Maximum Duty Cycle не змінювався і лишається 0.95.
Фізичний STOP не натискався.

### Записані підтвердження оператора

1. Фізичне підтвердження:
платформа закріплена, обидва гальма фізично затиснуті, колеса не зрушили,
фізичний STOP досяжний, оператор присутній,
SA вгору, SB вгору, SC вгору, SD вгору,
лівий стік у нейтралі, правий стік у нейтралі.
Це підтвердження саме по собі не є допуском ARM, RELEASE, STOP RESET або руху.

2. Метод duty:
лише командний clamp ±0.02 плюс спостереження RTData.
Maximum Duty Cycle = 0.95 не змінювати.

3. Допуск етапу:
підготовлений перший контрольований пуск обох приводів допущений раніше поверненим текстом етапу.
Автоматичний ARM і автоматичний RELEASE не допускаються.
ARM лише пізнішою окремою явною командою.
RELEASE гальм не допущений.
Native MANUAL і тяга стіками не допущені.
Коротка команда лише через production clamp не вище ±0.02.
Якщо `|duty| > 0.02` або fault ≠ 0 — негайний STOP.
Запис VESC, Pixhawk `PARAM_SET`, зміна CAN Mode, USB, другий serial owner і STOP RESET не допущені.
Після короткої команди лишити HOLD/DISARMED.

### Свіжий read-only зріз

UTC 2026-12-14T13:21:39Z.
Boot: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.

- HOLD mode 4 / DISARMED true
- STOP latch true, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- ExternalNav TX OFF, sent 0
- `movement_allowed=false`, `motion_permitted=false`, `drive_control_activated=false`
- Owner PID 130926 єдиний власник `/dev/ttyACM1`
- `/dev/ttyACM0` вільний і не відкривався
- USB VESC немає

RTData FRESH:
- лівий ID=2: duty 0.0004546642303466797, RPM 0.0, motor current 0.0 A, battery current 0.0 A, fault 0, 64.25 V, age 0.006 s
- правий ID=1: duty -0.00020647048950195312, RPM -0.0, motor current 0.0 A, battery current 0.0 A, fault 0, 64.5 V, age 0.006 s

### Live production command path

Статус: BLOCKED.

Перевірено живий Owner, launcher і payload. First-motion не вмикався.

Відсутня точна ланка:
живий HOLD-only launcher `start_hold_only.py` не передає `--first-motion-traction`.
Поточний cmdline:
`hold_runner --brake-hold-only --functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751`
без `--first-motion-traction` і без `--web-arm-boot-id`.

Додатково відсутнє:
- `/var/lib/ugv-day42-first-motion`
- first-motion модулі в live Owner payload
- `owner_wiring.py` / `UGVTRACTN1` у live Owner payload

Код `--first-motion-traction` є в `hold_runner.py`, але live launcher його не вмикає.
Увімкнення цього прапорця або встановлення first-motion є live config change і зараз не допускалось окремим текстом.
Тому шлях не вмикався.

Без цього live production path коротку команду ±0.02 після окремого ARM надіслати нічим, крім native MANUAL або стіків. Ці шляхи етап заборонив.

Окрему явну команду ARM зараз запитувати не можна:
- live cmdline не має `--web-arm-boot-id`
- `--brake-hold-only` виключає Web ARM
- live command path BLOCKED

### Аварійне відсікання і гальма

Програмне відсікання лишається встановленим:
persist `STOP_CUTOFF_INSTALLED`, `UGVSTOPC1`, `cutoff_live_tx=1`, `traction=BLOCKED`, `auto_resume=0`.
Readiness `CUTOFF_INSTALLED_READY`, `live_motion=BLOCKED`.
`traction_readiness.ready=false`, `BRAKE_HOLD_ONLY`.
GPIO17 FRONT = RELEASED.
Фізичний STOP не натискався.

Нове фізичне підтвердження оператора закриває попередню відсутність підтвердження гальм і досяжності STOP для цього етапу.
PWM 999/999 лишається командою APPLY.
`physical_drive_interlocked=false`.
`native_elrs_interlock=UNVERIFIED`.

### Чи можна зараз запитувати окремий ARM

Ні.
Спочатку потрібен окремий допуск на live first-motion command path.
Навіть після такого допуску ARM лишається окремою явною командою і зараз не виконується.

## Залишкові блокери після підтверджень етапу

- Live production command path BLOCKED: немає `--first-motion-traction` у HOLD-only launcher і немає live first-motion modules/dir.
- Окремий ARM зараз не можна запитувати: немає `--web-arm-boot-id`, діє `--brake-hold-only`.
- RELEASE не допущений. `BRAKE_HOLD_ONLY`.
- Native MANUAL і стіки не допущені.
- Maximum Duty Cycle лишається 0.95. Метод лише clamp + RTData.
- `physical_drive_interlocked=false`.
- `native_elrs_interlock=UNVERIFIED`.
- Перший пуск NOT RUN.

## Наступна конкретна практична дія

1. Не виконувати ARM, RELEASE, STOP RESET і рух.
2. Не надсилати моторні команди.
3. Не вмикати `--first-motion-traction` без окремого допуску на цю live зміну.
4. Повернути точний текст допуску на live first-motion command path, якщо оператор хоче відкрити production clamp.
5. Перший пуск лишається NOT RUN.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і `--first-motion-traction`.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Live enable first-motion command path

База цього кроку: `cd62b83148a483c28d021b926b1a3031db447ac5`.
Оператор допустив live enable first-motion command path.
Цей допуск не є ARM, RELEASE, STOP RESET або рухом.
ARM не виконувався. RELEASE не виконувався. Моторні команди не надсилались.
Maximum Duty Cycle = 0.95 не змінювався.
Pixhawk `PARAM_SET` не виконувався. CAN Mode не змінювався.
Другий serial owner не створювався. `/dev/ttyACM0` не відкривався.

Фізичне підтвердження повторене:
платформа закріплена, гальма затиснуті, фізичний STOP досяжний, оператор присутній,
SA вгору, SB вгору, SC вгору, SD вгору, лівий стік у нейтралі, правий стік у нейтралі.

### Зріз перед enable

UTC 2026-12-14T13:23:07Z.
Boot: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.
HOLD / DISARMED, STOP latch, inhibit, APPLY 999/999, TX OFF, `movement_allowed=false`.
Owner PID 130926 єдиний власник `/dev/ttyACM1`.
`--first-motion-traction` ще був відсутній.
`/var/lib/ugv-day42-first-motion` ще був відсутній.

### Що змінено

Backup launcher: `/var/lib/ugv-day43-first-motion/backup-20261214T132346Z/start_hold_only.py`.

Встановлено `/var/lib/ugv-day42-first-motion/`:
- `brake_traction.py`
- `controlled_mission_state.py`
- `linear_traction_mission.py`
- `owner_loop.py`
- `owner_traction_transport.py`
- `owner_wiring.py`
- `profile_alignment.py`
- `linear_controller.py`
- `motion_gate.py`
- `ugv_auto_traction.lua`
- `auto_traction_command.lua`
- `mission_package.json`

`TRACTION.lock` не створювався.
Import test: `IMPORT_OK`, `VESC_DUTY_LIMIT=0.02`, `MAX_MILLI=200`.

Оновлено `/usr/local/libexec/ugv/start_hold_only.py`:
додано лише `--first-motion-traction`.
`--brake-hold-only` збережено.
`--web-arm-boot-id` не додавався.

Owner restart HOLD-only виконано.
HMI auth не перезапускався.
Pixhawk Lua не встановлювалась. `/APM/scripts` не змінювались.

### Зріз після enable

UTC 2026-12-14T13:23:53Z, повтор UTC 2026-12-14T13:24:02Z.
Той самий boot `3a16863c-1c07-436b-8b0e-2325415dd751`.
Owner PID 137684, active/running, NRestarts 0.
Єдиний власник `/dev/ttyACM1`. `/dev/ttyACM0` вільний.
Cmdline містить `--brake-hold-only` і `--first-motion-traction`.
`--web-arm-boot-id` відсутній.

- HOLD mode 4 / DISARMED
- STOP latch, `reset_available=false`
- inhibit YES
- APPLY 999/999 FRESH, `brake_release=HOLD`
- TX OFF, sent 0
- `movement_allowed=false`
- `drive_control_activated=false`
- `traction_readiness.ready=false`, `BRAKE_HOLD_ONLY`
- CAN_FORWARD marker присутній
- RTData FRESH: лівий duty 0.00047779083251953125, RPM 0.0, струми 0.0 A, fault 0, 64.25 V
- RTData FRESH: правий duty -0.00023639202117919922, RPM -0.0, струми 0.0 A, fault 0, 64.5 V

Owner стартував з `--first-motion-traction` і не завершився `TRACTION_LOCKED` / `STOP_CUTOFF_REQUIRED` / import error.
Journal не містить Traceback після restart.
Шлях присутній і мотори не командує: HOLD-only, STOP cutoff, APPLY, `movement_allowed=false`.

### Статус шляху

Owner first-motion path: ENABLED, HOLD-only, traction blocked.
Моторна команда не надсилалась.

Pixhawk consumer `ugv_auto_traction.lua` на FC цим кроком не встановлювався і не перевірявся новим serial-вікном.
Попередні докази: mission Lua не була live motion path.
Тому наскрізна команда до VESC після майбутнього ARM ще потребує окремого підтвердження або допуску Pixhawk Lua consumer.

### Чи можна зараз запитувати окремий ARM

Ні.
Live cmdline як і раніше без `--web-arm-boot-id`.
`--brake-hold-only` виключає Web ARM.
ARM цим кроком не запитувався і не виконувався.

## Залишкові блокери після enable first-motion

- Окремий ARM зараз не можна запитувати: немає `--web-arm-boot-id`, діє `--brake-hold-only`.
- RELEASE не допущений. `BRAKE_HOLD_ONLY`.
- Native MANUAL і стіки не допущені.
- Pixhawk Lua consumer `ugv_auto_traction.lua` не встановлений цим кроком.
- Maximum Duty Cycle лишається 0.95.
- Перший пуск NOT RUN.

## Наступна конкретна практична дія

1. Не виконувати ARM, RELEASE, STOP RESET і рух.
2. Не надсилати моторні команди.
3. Окремо вирішити допуск Web ARM opt-in, якщо оператор хоче пізніше дати явну команду ARM.
4. Окремо підтвердити або допустити Pixhawk Lua consumer перед короткою командою.
5. Перший пуск лишається NOT RUN.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і не надсилає traction command.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Pixhawk consumer Lua: зупинка через другий autoload

База цього кроку: `bd5e481e157a00d889ad2006b34d1e0c1076a1df`.
Оператор допустив live install Pixhawk consumer `ugv_auto_traction.lua`.
Цей допуск не є ARM, RELEASE, STOP RESET або рухом.
ARM не виконувався. RELEASE не виконувався. Моторні команди не надсилались.
Pixhawk `PARAM_SET` не виконувався. CAN Mode не змінювався.
Maximum Duty Cycle = 0.95 не змінювався.
Другий serial owner не створювався. `/dev/ttyACM0` не відкривався.
Owner не зупинявся. Exclusive serial для Lua install не відкривався.

Фізичне підтвердження:
платформа закріплена, гальма затиснуті, фізичний STOP досяжний, оператор присутній,
SA вгору, SB вгору, SC вгору, SD вгору, лівий стік у нейтралі, правий стік у нейтралі.

### Свіжий зріз

UTC 2026-12-14T13:27:34Z.
Boot: `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.
HOLD / DISARMED, STOP latch, inhibit, APPLY 999/999 FRESH, TX OFF.
`movement_allowed=false`, `drive_control_activated=false`.
`traction_readiness.ready=false`, `BRAKE_HOLD_ONLY`.
Owner PID 137684 єдиний власник `/dev/ttyACM1`.
Cmdline містить `--first-motion-traction` і `--brake-hold-only`.
`--web-arm-boot-id` відсутній.
RTData FRESH: лівий duty 0.0004105567932128906, RPM 0.0, струми 0.0 A, fault 0, 64.25 V.
RTData FRESH: правий duty -0.00024139881134033203, RPM -0.0, струми 0.0 A, fault 0, 64.5 V.
`/var/lib/ugv-day42-first-motion/ugv_auto_traction.lua` на Pi присутній.

### Чому install зупинено

Наявна first-motion Lua install procedure окремо не існує.
Наявний Pixhawk Lua install path: `DAY 30/web-direct-lua-install.py`.
Він пише лише `/APM/scripts/ugv_brake.lua`.
DAY42 вимагає в `/APM/scripts` рівно один autoload `.lua`: `ugv_brake.lua`.
Зайвий autoload `.lua` = FAIL.
Rover 4.7.2 autoload завантажує кожен `*.lua` у `/APM/scripts`.

Запис `/APM/scripts/ugv_auto_traction.lua` створив би другий autoload.
Наявна процедура не вимагає злиття consumer у `ugv_brake.lua`.
Тому злиття не виконувалось.
Другий autoload не створювався.
`ugv_brake.lua` не замінювався.
Pixhawk файли цим кроком не змінювались.

Статус: BLOCKED.
Причина: install `ugv_auto_traction.lua` як окремого `/APM/scripts/*.lua` порушує правило одного autoload.
Consumer на Pixhawk не встановлений.

`ugv_brake.lua` лишається єдиним autoload за наявною процедурою.
Новий live Lua inventory цього кроку не знімався, бо exclusive serial не відкривався.
Встановленого live readback consumer на Pixhawk немає без exclusive serial.
Consumer на FC цим кроком не підтверджений як присутній.

### Зріз після зупинки

UTC 2026-12-14T13:28:06Z.
Той самий boot `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.
Owner PID 137684, active/running, NRestarts 0.
Єдиний власник `/dev/ttyACM1`. `/dev/ttyACM0` вільний.
HOLD mode 4 / DISARMED, STOP latch, inhibit, APPLY 999/999 FRESH, TX OFF.
`movement_allowed=false`, `drive_control_activated=false`.
`traction_readiness.ready=false`, `BRAKE_HOLD_ONLY`.
Cmdline містить `--first-motion-traction` і `--brake-hold-only`.
`--web-arm-boot-id` відсутній.
RTData FRESH: лівий duty 0.0004456043243408203, RPM 0.0, струми 0.0 A, fault 0, 64.25 V.
RTData FRESH: правий duty -0.00022411346435546875, RPM -0.0, струми 0.0 A, fault 0, 64.5 V.
Pixhawk файли не змінювались.

### Чи можна зараз запитувати окремий ARM

Ні.
Немає `--web-arm-boot-id`.
`--brake-hold-only` виключає Web ARM.
Pixhawk consumer не встановлений.

## Залишкові блокери після зупинки Lua consumer

- Pixhawk consumer `ugv_auto_traction.lua` не встановлений.
- Другий autoload заборонений наявною процедурою.
- Злиття в `ugv_brake.lua` наявна процедура не вимагає і не виконувалось.
- Окремий ARM зараз не можна запитувати.
- RELEASE не допущений. `BRAKE_HOLD_ONLY`.
- Native MANUAL і стіки не допущені.
- Перший пуск NOT RUN.

## Наступна конкретна практична дія

1. Не встановлювати другий autoload.
2. Не виконувати ARM, RELEASE, STOP RESET і рух.
3. Не надсилати моторні команди і не робити PARAM_SET.
4. Якщо оператор хоче consumer, потрібен окремий допуск на злиття `ugv_auto_traction.lua` в єдиний `ugv_brake.lua` або інший явно допущений механізм, який не створює другий autoload.
5. Перший пуск лишається NOT RUN.

Цей звіт не відкриває ARM, RELEASE, STOP RESET, рух, PARAM_SET і не встановлює другий autoload Lua.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

## Підготовка інтеграції Lua consumer у єдиний ugv_brake.lua

База цього кроку: `ee9df6aed20d1042181a471ef177559d25be7e98`.
Оператор допустив підготовку інтеграції traction consumer у єдиний `ugv_brake.lua`.
Це не допуск live встановлення на Pixhawk.
Live запис на FC не виконувався. Owner не зупинявся. Exclusive serial не відкривався.
ARM, RELEASE, STOP RESET, рух, PARAM_SET і моторні команди не виконувались.
Maximum Duty Cycle = 0.95 не змінювався. CAN Mode не змінювався.

### Що інтегровано

Кандидат: `DAY 43/lua_consumer/ugv_brake.lua`.
SHA256 `f1f9326ee49b521404aabcc67a49cfc3031b9779f2a3ac041a21db1866a22a55`.
База: живий cutoff Lua `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`.
Consumer: `DAY 42/first-motion/ugv_auto_traction.lua`.
Другий autoload не створювався. `DAY 42/stop_traction_cutoff/ugv_brake.lua` не змінювався.

У єдиний файл додано:
- прийом `UGVTRACTN1` на тому самому Owner link
- milliduty ±200
- `vehicle:set_steering_and_throttle(0, duty)`
- командний clamp ±0.02
- єдиний арбітраж тяги після запису гальмівного PWM

### Гальма, STOP, persist, failsafe, no-auto-resume

Збережено APPLY/RELEASE, CH8, WEB-direct, isolated service, APPLY-only handoff.
STOP cutoff як і раніше: немає свіжого `UGVSTOPC1` = CUTOFF, дозвільного значення немає.
`request_cutoff()` ставить HOLD mode 4 і DISARM. ARM не викликається.
Поки cutoff latched, RELEASE не знімає APPLY 999/999.
Persist лишається Owner-записом `/var/lib/ugv-day42-stop-cutoff/`. Persist не вмикає рух і не знімає блок тяги.
Автоматичного відновлення руху немає.

### Єдиний арбітраж

ELRS CH3, Owner WEB і AUTO не командують тягу разом.
Owner WEB traction лишається 0. AUTO і Owner first-motion використовують один wire `UGVTRACTN1`.
Якщо CH3 не в нейтралі, команда тяги = 0.
DISARMED, HOLD, STOP latch, APPLY, `UGVB_APPLY_ONLY=1`, SERVICE ≠ 0 і відсутність ARM/RELEASE тримають вихід тяги 0.
Inhibit, `BRAKE_HOLD_ONLY` і TX OFF лишаються Owner-захистами: Lua їх не читає, Owner тримає milliduty 0.
Поточний STOP cutoff як і раніше latched, тому навіть після пізнішого install вихід тяги лишається 0, доки немає окремого ARM і RELEASE.

DAY42 факт лишається: `set_steering_and_throttle()` у Rover працює в GUIDED і не перехоплює native MANUAL. Фактичний ELRS cutoff як і раніше HOLD+DISARM.

### Clamp команди ±0.02

Lua відкидає milliduty поза ±200 і обмежує команду duty до ±0.02.
Це обмеження команди. Воно не є гарантією фактичного VESC duty при Maximum Duty Cycle = 0.95 і Current Control.
Фактичний duty пізніше спостерігається лише через RTData. Зараз моторні команди не надсилались.

### Цільові перевірки

`python -m unittest "DAY 43.test_lua_consumer_integration"`: 9 tests, OK.
Локального Lua interpreter на цій Windows-машині немає. Runtime harness Lua не запускався.
Загальні аудити, CAN discovery, VESC readback і перевірки пульта не повторювались.

### Backup і rollback

Готові без зупинки Owner:
- `DAY 43/lua_consumer/backup/ugv_brake.lua` SHA256 `fb6913cba4cc8910a22a6c2779fb0151e1160a7372edc923bafc72255b5206a8`
- `/var/lib/ugv-day43-lua-consumer/backup/ugv_brake.lua.attested` той самий hash
- джерело Pi copy: `/var/lib/ugv-day30-4e59f5a/candidate.lua`

FC live backup NOT RUN: свіжий download `/APM/scripts/ugv_brake.lua` потребує exclusive serial і зупинки Owner.
Процедура: `DAY 43/LUA-CONSUMER-INSTALL-PROCEDURE.md`.
Installer `DAY 30/web-direct-lua-install.py` пише лише `ugv_brake.lua` і не робить PARAM_SET.

### Live install

Live install NOT RUN. Pixhawk файли не змінювались.
`ugv_brake.lua` на FC лишається попередній єдиний autoload.

### Короткий захищений зріз

UTC 2026-12-14T13:37:59Z.
Boot `3a16863c-1c07-436b-8b0e-2325415dd751`.
`sudo -n true` = PASS.
Owner PID 137684 єдиний власник `/dev/ttyACM1`. `/dev/ttyACM0` вільний.
HOLD / DISARMED, STOP latch, inhibit, APPLY 999/999 FRESH, TX OFF.
`movement_allowed=false`, `BRAKE_HOLD_ONLY`.
RTData FRESH: лівий duty 0.0003941059112548828, правий duty -8.744001388549805e-05, струми 0.0 A, fault 0.

### Наступна конкретна дія

Окремий операторський допуск на live встановлення інтегрованого `ugv_brake.lua` з вимкненою тягою.

Точний текст допуску:

«Допускаю live встановлення інтегрованого `/APM/scripts/ugv_brake.lua` з `DAY 43/lua_consumer/ugv_brake.lua` наявним `DAY 30/web-direct-lua-install.py`. Тяга лишається вимкненою. Це не ARM, не RELEASE, не STOP RESET і не рух. Дозволяю зупинку Owner лише на exclusive serial window, backup поточного FC `ugv_brake.lua`, запис лише одного autoload `ugv_brake.lua`, Lua restart і повернення HOLD-only Owner. PARAM_SET не допускаю. Maximum Duty Cycle не змінювати. Другий autoload не створювати. Моторні команди не надсилати. Платформа закріплена, гальма затиснуті, фізичний STOP досяжний, оператор присутній, SA/SB/SC/SD вгору, стіки в нейтралі.»

Цей звіт не відкриває live install, ARM, RELEASE, STOP RESET, рух, PARAM_SET і не надсилає traction command.

## GitHub SHA

Опублікований tip після commit/push звіряється `git ls-remote` і не підставляється сам у себе в цей файл.

LIVE MOTION: BLOCKED.
Owner first-motion path: ENABLED, HOLD-only, not commanding.
Pixhawk consumer Lua: підготовлено в єдиному кандидаті `ugv_brake.lua`. Live install NOT RUN.
CAN config read: OK, обидва VESC. Повторно не читалось.
USB_NOT_CONNECTED.
Перший пуск: NOT RUN.
