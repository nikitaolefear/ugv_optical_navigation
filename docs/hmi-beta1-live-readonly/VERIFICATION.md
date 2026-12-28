# Перевірки HMI LIVE_READONLY · UGV №1 Beta 1.0

Інтеграційна гілка: `integration/ugv-beta1-live-readonly`.
Frontend LIVE_READONLY читає Backend `/api/beta1`. Fixtures лишаються для локальних перевірок.
Raspberry Pi не змінювався. Merge в main не виконувався.

## Автотести

```
node --test tests/power-status.test.cjs tests/live-readonly.test.cjs tests/adapter-readonly.test.cjs
```

Результат: 13/13 pass.

## HTTP

- DEMO `GET /api/beta1/state` → `transport=DEMO`.
- LIVE_READONLY `GET /hmi/profile` → `observer`, `commands_allowed=false`, `data_source=LOCAL_FIXTURE`, `cursor2_adapter=PENDING`.
- LIVE_READONLY `POST /api/beta1/commands` `{"action":"STOP"}` → `403` `{"error":{"code":"live_readonly"}}`.
- DEMO STOP з UI надіслав команду і показав підтверджений стан; ARM лишається доступним.

## Браузер · Sigma

Емуляція landscape/portrait: 1280x800, 800x1280, 1920x1200, 1200x1920.

- DEMO: банер `DEMO · Backend`, роль `ОПЕРАТОР`, джерело `/api/beta1`, STOP як команда.
- LIVE_READONLY: банер `LIVE_READONLY · лише перегляд`, роль `СПОСТЕРІГАЧ`, джерело локальний fixture.
- LIVE_READONLY: ARM/START/PAUSE/RESUME/CANCEL/RESET disabled; STOP лише статус.
- DEMO після STOP: SERVICE_ON блокується з причиною `stop_latched`; RESET STOP лише після підтвердження, без ARM/RELEASE/START.
- Fixtures `unknown` / `stale` / `fault` / `unavailable` підписують статуси явно, без DEMO чисел.

Скріншоти в цьому каталозі.
