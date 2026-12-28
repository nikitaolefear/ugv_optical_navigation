# Контракт CURSOR №1 · LIVE_READONLY

CURSOR №2 підготував Backend-профіль `LIVE_READONLY` і read-only адаптер фізичного Owner.
Frontend не читає Owner напряму і не викликає `/api/beta1/owner/*`.

## Що показувати

`GET /api/beta1/state` і `/telemetry`:

- `transport` = `LIVE_READONLY`
- `deployment.readonly` = true
- `deployment.commands_blocked` = true
- `deployment.live_confirmed` = false
- `deployment.live_drive_deployed` = false
- `armed`, `stop`, `confirmed_brake`, `pwm_us`, `power.*` брати лише зі свіжого стану
- невідоме лишати невідомим; PWM 999 не підписувати як доведений механічний затиск

Банер: `LIVE READONLY · фізичний Owner · команди заблоковано`.
Не показувати DEMO-банер і не ховати STOP.

## Що вимкнути

Поки `transport=LIVE_READONLY` або `deployment.commands_blocked=true`:

- ARM, DISARM, START, PAUSE, RESUME, CANCEL, SERVICE, APPLY, RELEASE
- вибір плану і DEMO-цикли
- інженерне керування гальмами
- будь-який напис, що ровер готовий до руху

Єдина дозволена командна кнопка: STOP. Вона фіксує latch у Beta і не є записом у фізичний Owner.

`adapter.js` зараз вважає `isDemo()` хибним для будь-якого транспорту крім DEMO. Цього недостатньо:
кнопки руху треба явно блокувати за `LIVE_READONLY`.

## Помилки

- `409 {"error":{"code":"readonly"}}` — команда заборонена профілем
- `503 {"error":{"code":"readonly"}}` — інженерний маршрут недоступний
- `503 {"error":{"code":"transport_unavailable"}}` — профіль LIVE, не LIVE_READONLY

Не повторювати команду автоматично. Не підставляти DEMO-кадри.

## Карта

Фізичний профіль карти: маркери 23/24/25. DEMO-коридор 0–10 для цього режиму не використовувати.
Позиція може бути `null`, доки Owner не підтвердив числову координату.

## Перевірка Frontend

1. Відкрити HMI проти Backend `LIVE_READONLY`.
2. Побачити DISARMED, STOP, APPLY, PWM 999, АКБ/VESC зі своїх джерел.
3. Натискання ARM має лишити UI без руху і показати відмову readonly.
4. Інженерна сторінка недоступна.
5. STOP лишається видимим.
