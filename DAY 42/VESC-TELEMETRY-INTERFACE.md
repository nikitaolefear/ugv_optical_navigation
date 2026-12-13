# DAY42 — наявний інтерфейс телеметрії VESC

Дата зрізу до допуску: 13.12.2026, Pi UTC 17:42:47–17:43:03.
Дата зрізів після допуску подачі живлення: Pi UTC 17:46:48 і 17:47:44.
Boot: `b1efeac9-4748-4679-8426-54d46ab4f252`.
Нову телеметричну шину не створювали.
`SERVO_OUTPUT_RAW` / PWM не є телеметрією VESC.
Після вікна очікування наявний інтерфейс телеметрії VESC так і не з’явився.

## Висновок

Наявного live-інтерфейсу фактичної телеметрії VESC немає.

Немає наявного live-шляху для:

- duty cycle
- RPM
- motor current
- battery current
- fault codes VESC

Це точна відсутність, не припущення про майбутній інтерфейс.

## Що перевірено

Репозиторій і короткий read-only зріз уже встановлених Owner/VESC шляхів:

| Шлях | Результат |
| --- | --- |
| HTTP `/api/state` | немає duty, VESC, milliduty, RPM, струму, fault code |
| HTTP `/api/owner-diagnostics` | немає duty, VESC, RPM, струму VESC, fault code VESC. `sys_status` містить лише `age_s/at/enabled/health/present` |
| HTTP `/api/production-stop` | немає duty/VESC телеметрії. `traction_readiness.ready=false`, причина `BRAKE_HOLD_ONLY` |
| HTTP `/api/externalnav` | немає телеметрії VESC |
| USB | лише Holybro Pixhawk6C і системні hub/диск. Окремого VESC USB немає |
| Serial | `/dev/ttyACM0`, `/dev/ttyACM1` — Pixhawk. `/dev/ttyAMA10` — бортовий UART Pi, без власника, не VESC |
| CAN | інтерфейсів немає |
| Процеси | немає `vesc`, `vesc_tool`, duty, `--first-motion-traction` |
| VESC Tool на Pi | відсутній |
| Python `vesc` / `pyvesc` | відсутні |
| Payload filenames | 0 збігів `vesc` / `duty` / `milliduty` / `erpm` / `esc_telem` |
| Owner cmdline | HOLD-only. `--first-motion-traction` відсутній |
| `/var/lib/ugv-day42-first-motion` | відсутній |

`fault` у HTTP є службовим полем Owner/ExternalNav/brake, не fault code VESC.
Pixhawk `SYS_STATUS` / `BATTERY_STATUS` у наявному HMI telemetry — батарея/стан FC, не VESC.

## Найближчі наявні шляхи, які не є телеметрією VESC

1. Pixhawk PWM команди тяги: `SERVO1/3/4`, function 74, `MOT_PWM_TYPE=0`. Це команда, не duty VESC.
2. Owner brake PWM 999/999 APPLY. Це команда гальм.
3. Owner `NAMED_VALUE_INT` `UGVSTOPC1`. Це cutoff TX, не телеметрія VESC.
4. Встановлений `production_stop/cutoff.py` з `DUTY_LIMIT = 0.02` і milliduty clamp. Це програмний ліміт команди, не вимір VESC. Live milliduty не публікується, бо `--first-motion-traction` вимкнений.
5. Репозиторний `DAY 42/first-motion/` шлях `UGVTRACTN1`. Не встановлений як live motion path.
6. Історичний DAY 27 опис VESC Tool read-only. На живому Pi VESC Tool немає. VESC зараз знеструмлені.
7. Історичний DroneCAN/ESC опис. На живому Pi CAN немає. `DAY 42/first-motion/mission_package.json` фіксує `can: disconnected_not_used`.

## Ліміт duty ±0.02 без запуску моторів

Підтвердити можна лише програмний ліміт команди:

- встановлений Owner `cutoff.py` містить `DUTY_LIMIT = 0.02`
- milliduty clamp: `milliduty = duty * 10000`, межа ±200
- значення понад ±0.02 у cutoff дає duty 0 і причину `DUTY_LIMIT`
- `MOT_THR_MAX` не є лімітом duty VESC
- PWM не є duty VESC

Це не підтверджує фактичний ліміт у конфігурації VESC і не є виміром duty на виході VESC.

Фактичний ліміт VESC ±0.02 без запуску моторів вимагає читання конфігурації VESC або наявної телеметрії duty при нульовій команді.
Для цього потрібне живлення VESC.
Мотори при такому читанні лишаються без команди.
Після допуску подачі живлення наявний інтерфейс так і не з’явився.
VESC Tool на Pi відсутній. Конфігурацію VESC прочитати нічим.
Фактичний ліміт VESC не підтверджений. Статус: `DUTY_NOT_OBSERVED`.
Мотори не запускались і не запускатимуться, щоб створити вимір.
