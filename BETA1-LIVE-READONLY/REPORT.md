# Звіт інтеграції LIVE_READONLY · UGV №1 Beta 1.0

Гілка: `integration/ugv-beta1-live-readonly`
Бази: DEMO `d63a230`, installer `e5db153`, Frontend `2a20a6e`, адаптер `9805887`.
Pi не змінювався. Owner не змінювався. Фізичний командний контур не відкривався.
Merge в main не виконувався.

## Що зроблено

- Об'єднано Frontend, Backend і Physical Owner Adapter.
- LIVE_READONLY читає фактичний Backend `/api/beta1`.
- Fixtures лишаються лише для `serve.py --fixtures`.
- Усі операторські POST, включно зі STOP, дають `409 readonly`.
- STOP у UI є індикатором фізичного стану Owner.
- `/owner/frame` лишається внутрішнім шляхом simulator.
- Інженерні маршрути `503 readonly`. Без інженерної сесії Frontend дає `401`.
- Backend `/api/beta1` без Bearer дає `401`. Обходу немає.
- UNKNOWN до появи Owner, STALE після втрати адаптера, FAULT з власного джерела.
- DEMO-кадри і DEMO-напруга не підставляються.
- Адаптер не відкриває serial, CAN, GPIO.
- DEMO installer SHA не змінено: `3ab09b39c1c4498585fdbb87a5fe1c56d99eec829d39d2e18052e0f4ecdaa5d9`.

## Cookie 8082

Історичний curl власника без cookie успішний. Знімок HMI вимагає сесію.
Живе повторне читання Pi: UNVERIFIED.
Адаптер робить GET як є. 401 закриває телеметрію 8082. Сесія не вигадується.

## Перевірки

- Backend LIVE_READONLY: 9/9
- Adapter: 8/8
- Frontend: 11/11
- `check_integration.py`: INTEGRATION_PASS
- `check_e2e.py`: E2E_PASS
- Браузер: джерело Backend, 63.25 В, STOP активний як статус, ARM/START вимкнені.
