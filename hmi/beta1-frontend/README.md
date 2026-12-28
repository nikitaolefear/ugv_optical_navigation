# UGV №1 — Web HMI Beta 1.0 · DEMO і LIVE_READONLY

Сенсорний інтерфейс оператора зі збереженими розділами Beta 1.0 і окремим
профілем перегляду фізичної телеметрії.

Інтеграційна гілка: `integration/ugv-beta1-live-readonly`.
Бази: DEMO `d63a230`, installer `e5db153`, Frontend `2a20a6e`, адаптер `9805887`.
У main не зливалось. Raspberry Pi не змінювався.

## Профілі

| Профіль | Роль | Джерело даних | Команди |
|---|---|---|---|
| DEMO | ОПЕРАТОР | локальний Backend `/api/beta1` | як у чинному DEMO; після STOP SERVICE дає `stop_latched`, скидання лише підтвердженим RESET |
| LIVE_READONLY | СПОСТЕРІГАЧ | фізичне live-джерело · Owner через Backend `/api/beta1` | усі фізичні команди, включно зі STOP, заблоковано |

Fixtures у `fixtures/` лишаються лише для локальних перевірок: `serve.py --fixtures`.

## LIVE_READONLY

Показуються Pixhawk CONNECTED окремо від режиму FC, EKF, АКБ, VESC, ESC Telemetry, гальма, STOP, Inhibit, оптична навігація.
`telemetry.speed_mps=null` відображається як «Невідомо»; достовірний нуль — як `0.00 м/с`.
Канали `telemetry.data.esc.channels` не ототожнюються з VESC C/D або АКБ.
Статуси `UNKNOWN`, `UNAVAILABLE`, `STALE`, `FAULT` підписані явно.
Симуляційні значення DEMO не підставляються.

STOP лишається видимим як фізичний статус і на ровер не надсилається.

## Запуск LIVE_READONLY проти локального Backend

Спочатку Backend LIVE_READONLY і адаптер, потім:

```powershell
python serve.py --host 127.0.0.1 --port 8765 --profile LIVE_READONLY
```

Локальна перевірка UI без Backend:

```powershell
python serve.py --host 127.0.0.1 --port 8766 --profile LIVE_READONLY --fixtures --fixture unknown
```

## Перевірки

```powershell
node --test hmi/beta1-frontend/tests/power-status.test.cjs
node --test hmi/beta1-frontend/tests/live-readonly.test.cjs
node --test hmi/beta1-frontend/tests/adapter-readonly.test.cjs
```

## Межі

- Frontend не викликає `/api/beta1/owner/*`.
- Автентифікацію Backend не обходити.
- Fixtures не є LIVE-підключенням.
