# DAY44 — Rover 4.7.2: одночасний Motor Test?

Базовий коміт: `38b7322`

Джерело: тег **Rover-4.7.2**  
`https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/Rover/motor_test.cpp`

## Вердикт

**Pixhawk / Rover 4.7.2 не підтримує одночасний Motor Test двох приводів.**

Друга `MAV_CMD_DO_MOTOR_TEST` **замінює** першу: у FC є лише один активний `motor_test_instance`.

## Доказ з коду

1. Єдиний статичний екземпляр:

```cpp
static AP_MotorsUGV::motor_test_order motor_test_instance;
```

2. Кожен новий старт перезаписує поля тесту (timeout, instance, throttle):

```cpp
motor_test_start_ms = AP_HAL::millis();
motor_test_timeout_ms = MIN(timeout_sec * 1000, MOTOR_TEST_TIMEOUT_MS_MAX);
motor_test_instance = motor_instance;
motor_test_throttle_type = throttle_type;
motor_test_throttle_value = throttle_value;
```

3. `motor_test_output()` викликає `output_test_pct/pwm` лише для **одного** `motor_test_instance`.

4. У `AP_MotorsUGV::output_test_pct` instance 3 = лише ThrottleLeft, instance 4 = лише ThrottleRight. Немає Motor Test, що одночасно крутить обидва skid-канали.

## Наслідок для Owner

| Дія | Рішення |
| --- | --- |
| `evidence/patch_service_dual_mt.py` | **НЕ встановлювати** |
| Owner gate `MOTOR_TEST_ALREADY_ACTIVE` | коректно блокує хибний overlap; на FC друга команда все одно скасувала б першу |
| Одночасне обертання C+D / прямолінійний рух | штатний skid-шлях: `vehicle:set_steering_and_throttle(0, duty)` через **UGVTRACTN1**, `DUTY_LIMIT=0.02` без змін |

## Live (без руху)

| Перевірка | Значення |
| --- | --- |
| dual MT patch на live | відсутній |
| `--first-motion-traction` у unit | вимкнено |
| dual MT patch потрібен | **ні** |

Докази: `evidence/rover-472-motor-test-simultaneous.json`, `evidence/day44-fc-mt-simultaneous-probe.json`, `evidence/day44-traction-presence.json`.
