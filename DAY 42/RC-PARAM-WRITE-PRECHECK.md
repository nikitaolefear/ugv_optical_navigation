# DAY42 — перевірка цільового PARAM_SET до запису

Базовий SHA: `f60ddea6f96cf69e2a95a7ee681c11429001d2bc`.
Прийнятий readback 92/92 не повторюється.

Прошивка: Rover 4.7.2, tag `Rover-4.7.2`, commit `fb773567896014da007bca58358704d4a0d8516f`.
Попередній live `flight_sw_version=67568383`.

## Підтримка значень

| Parameter | Ціль | Rover 4.7.2 | Висновок |
| --- | --- | --- | --- |
| `MODE1` | 4 Hold | `MODE1` values включають 4 | Підтримується |
| `MODE6` | 4 Hold | ті самі значення, що `MODE1` | Підтримується |
| `INITIAL_MODE` | 4 Hold | `CopyValuesFrom: MODE1` | Підтримується. Діє лише на boot |
| `FS_ACTION` | 2 Hold | 0 Nothing … 6 Loiter or Hold | Підтримується |
| `MOT_THR_MIN` | 0 | Range 0..20 | Підтримується |
| `MOT_THR_MAX` | 2 | Range 5..100 | Значення 2 не підтримується |
| `MODE2` | 4 Hold | лишається без запису | Без змін |

`PARAM_SET` у Rover 4.7.2 відхиляє лише NaN/Inf і відсутній параметр. Діапазон `@Range` сам по собі запис не блокує.

Після кожного `AP_MotorsUGV::output()` викликається `sanity_check_parameters()`:

- `_throttle_max` обмежується до 5..100
- `_throttle_min` обмежується до 0..min(20, `_throttle_max`)

Якщо записати `MOT_THR_MAX=2`, наступний motor output підніме робоче значення до 5. Цільовий readback тоді може повернути 5, а не 2. Ефективна стеля native MANUAL у Rover 4.7.2 не може бути 2%.

Мінімальна підтримувана стеля: `MOT_THR_MAX=5`.

## Дія throttle у native MANUAL

Rover 4.7.2 `ModeManual::update()` передає газ пульта в `g2.motors.set_throttle(desired_throttle)`.

`set_throttle()`:

1. Якщо FC не soft-armed, функція виходить і газ не застосовує.
2. Якщо armed, газ обмежується до `-MOT_THR_MAX .. +MOT_THR_MAX`.

Отже `MOT_THR_MAX` діє в native MANUAL лише після ARM. Поки DISARMED, тяга вже нульова через disarm. Поточний живий блок руху лишається: DISARMED, STOP latch, inhibit, `movement_allowed=false`, фізична ізоляція C/D.

`MOT_THR_MIN=0` прибирає нижню підлогу газу. Це потрібно, бо поточне `MOT_THR_MIN=6` вище за будь-яку стелю 5.

Порядок запису: спочатку `MOT_THR_MIN=0`, потім `MOT_THR_MAX`.

## Побічна дія MODE1=4

Live CH6=999 µs лежить у смузі MODE1. Після `MODE1=4` і валідного RC Pixhawk має сам вибрати Hold. Це дія карти режимів, не `SET_MODE`. Вікно запису має лишатися DISARMED і після цього допускати HOLD.

`FS_OPTIONS=0` лишається без змін. У Hold failsafe за замовчуванням ігнорується. Hold уже тримає нульову тягу. Автоповернення в Manual після відновлення RC немає: оператор сам перемикає режим.

## Rollback

Початкові значення з прийнятого readback:

| Parameter | Початкове | Ціль |
| --- | --- | --- |
| `MODE1` | 0 | 4 |
| `MODE6` | 10 | 4 |
| `INITIAL_MODE` | 0 | 4 |
| `FS_ACTION` | 0 | 2 |
| `MOT_THR_MIN` | 6 | 0 |
| `MOT_THR_MAX` | 100 | не 2; потрібне рішення оператора |
| `MODE2` | 4 | 4, без запису |

Файл rollback: `DAY 42/RC-PARAM-ROLLBACK.json`.

## Стан до допуску

PARAM_SET не виконувався. ARM, RELEASE, рух і STOP RESET не виконувались.
