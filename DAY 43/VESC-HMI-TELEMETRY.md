# DAY43 — HMI телеметрія VESC (offline)

Гілка: `feature/ugv-day43-vesc-hmi`.

## Що зроблено offline

- Планшетний UI для лівого і правого приводу на вже доступному `vesc.RTData` через існуючий `/api/telemetry` (потрібен login / `telemetry.view`).
- Поля: напруга, duty %, RPM, струм двигуна, струм батареї, fault, свіжість, стан приводу.
- Підсвітка перевищення фактичного `|duty| > 0.02` (2%).
- HMI-side mapping у `DAY 43/drive_setup/vesc_hmi_display.py` і відображення в candidate / live_hmi_installed frontend.
- Другого serial owner не створювали. Owner production path і Lua consumer не змінювались.

## Мапінг приводів

| Сторона | VESC ID | ESC Index | Pixhawk slot | SERVO | Function |
| --- | --- | --- | --- | --- | --- |
| Лівий | 2 | 1 | 1 | 2 | ThrottleLeft |
| Правий | 1 | 2 | 2 | 3 | ThrottleRight |

## Стани приводу (консервативно)

1. `state != FRESH` або відсутні duty/RPM/fault → **Телеметрія недоступна**
2. `fault_code != 0` → **Помилка**
3. `|RPM| < 30` і `|duty| ≤ 0.005` (0.5%) → **Нерухомий**
4. інакше → **Тяга активна**

## Live verify (окремо)

Live install, PARAM_SET, ARM, RELEASE, STOP RESET і рух у цій гілці не виконувались.
Перевірка живих чисел на планшеті — окремий крок після стабілізації Owner/Lua path CODEX.
