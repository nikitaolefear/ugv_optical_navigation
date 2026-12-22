# Сумісність API Beta 1.0

Джерела контракту:
- GitHub `API.md` і `README.md` Backend на SHA `0846a153059889773b31cd35abc7e8f058725842`
- опублікований Frontend CURSOR №1 на SHA `a255213ed4e83ed31ead5b30a1a12574d04f2ebf`

Транспорт лише `DEMO`. Автоматичної підстановки `LIVE` немає.

## Ролі та маршрути

| Вимога контракту | Симулятор |
|---|---|
| Лише simulator працює з `/owner/*` | Owner-клієнт використовує токен simulator |
| Опитування `GET /owner/request` ≤ 100 ms | цикл 50 ms |
| `POST /owner/frame` повний знімок DEMO | так, `ts_ms` зростає |
| TTL кадру 500 ms | Owner публікує кожні 50 ms |
| ACK після виконання, `ts_ms` кадру ≥ pending | так |
| Після рестарту Backend перший pending є STOP | Owner підтверджує STOP |
| Втрата зв'язку зупиняє тягу | так |
| Токени не в URL | так |

## Кадр Owner

Обов'язкові поля `transport`, `armed`, `stopped`, `safe`, `localized`, `oriented`, `position_m`, `speed_mps`, `inhibit`, `watchdog_ok`, `estop`, `brake`, `pwm_l_us`, `pwm_r_us`, `data` передаються.

Підсистеми `data`: battery, vesc_c, vesc_d, externalnav, camera, pi, pixhawk, can, mavlink, elrs, wifi, owner, safety, traction, brakes. Кожна має `ts_ms`, `demo: true`, `source: DEMO`.

`camera.markers` передається як список ID, бо Frontend показує `маркер ${id}`.
`externalnav.position_m` повторює позицію кадру, бо вкладка Навігація Frontend читає це поле.
`wifi.rssi` і `wifi.rssi_dbm` передаються разом: API згадує `rssi_dbm`, Frontend читає `rssi`.
`mavlink.command_ack` передається, бо вкладка Система Frontend читає це поле.

PWM 999/2000 відповідає прийнятим командам APPLY/RELEASE ровера. Приклад API `1500` є ілюстрацією формату; Backend перевіряє ціле число, не конкретне значення.

## Frontend CURSOR №1

`serve.py` проксує `/api/beta1` лише на `127.0.0.1:5051` і блокує `/owner/*`. Інтегрований запуск піднімає Backend симулятора на `5051`, Frontend на `8765` і DEMO-консоль на `5062`, без зміни файлів CURSOR №1.

Поле відстані Frontend має HTML `max="15"`. Сценарій `12,7 м` проходить. Маркери M0…M10 читаються з `state.profile`. Інженерний токен у Frontend не передається.

## Межі

Файли CODEX LOCAL і CURSOR №1 цим пакетом не змінюються.
Симулятор не є доказом фізичного приймання ровера.
