# Контракт CURSOR №1 · LIVE_READONLY

Backend-профіль `LIVE_READONLY` і read-only адаптер фізичного Owner підключені.
Frontend читає Backend `/api/beta1` і не викликає `/api/beta1/owner/*`.

## Що показувати

`GET /api/beta1/state` і `/telemetry`:

- `transport` = `LIVE_READONLY`
- `deployment.readonly` = true
- `deployment.commands_blocked` = true
- `deployment.live_confirmed` = false
- `deployment.live_drive_deployed` = false
- `armed`, `stop`, `confirmed_brake`, `pwm_us`, `power.*` брати лише зі свіжого стану
- `stop` у LIVE_READONLY є фізичним станом Owner (`stop_source=physical_owner`)
- невідоме лишати невідомим; PWM 999 не підписувати як доведений механічний затиск

Банер: `LIVE_READONLY · лише перегляд · команди заблоковано`.
Не показувати DEMO-банер і не ховати STOP.

## Що вимкнути

Поки `transport=LIVE_READONLY` або `deployment.commands_blocked=true`:

- ARM, DISARM, START, PAUSE, RESUME, CANCEL, SERVICE, APPLY, RELEASE, RESET
- STOP як команда; кнопка лишається індикатором
- вибір плану і DEMO-цикли
- інженерне керування гальмами
- будь-який напис, що ровер готовий до руху

## Помилки

- `409 {"error":{"code":"readonly"}}` — будь-яка операторська команда, включно зі STOP
- `503 {"error":{"code":"readonly"}}` — інженерний маршрут недоступний
- `503 {"error":{"code":"transport_unavailable"}}` — профіль LIVE, не LIVE_READONLY
- `401 {"error":{"code":"unauthorized"}}` — немає Bearer; обхід заборонений
- `403` — Frontend не відкриває `/owner/*`

Не повторювати команду автоматично. Не підставляти DEMO-кадри.

## Карта

Фізичний профіль карти: маркери 23/24/25. DEMO-коридор 0–10 для цього режиму не використовувати.
Позиція може бути `null`, доки Owner не підтвердив числову координату.
