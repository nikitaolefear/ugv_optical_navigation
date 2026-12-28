# UGV №1 — Web HMI Beta 1.0 · DEMO і LIVE_READONLY

Сенсорний інтерфейс оператора зі збереженими розділами Beta 1.0 і окремим
профілем перегляду фізичної телеметрії.

База: DEMO release `d63a23040b67afbe507ecf47590cda24b78cc5d3`.
Гілка `feature/ugv-beta1-hmi-live-readonly`. У main не зливалось.
Raspberry Pi не змінювався, live install не виконувався.

## Профілі

| Профіль | Роль | Джерело даних | Команди |
|---|---|---|---|
| DEMO | ОПЕРАТОР | локальний Backend `/api/beta1` | як у чинному DEMO |
| LIVE_READONLY | СПОСТЕРІГАЧ | локальні fixtures у `fixtures/` | усі фізичні команди заблоковано |

Перемикання: `?profile=DEMO` або `?profile=LIVE_READONLY&fixture=nominal`.
Fixtures: `nominal`, `unknown`, `stale`, `fault`, `unavailable`.

Остаточний адаптер Cursor №2 ще не підключено. Поточні JSON — тимчасові
припущення Frontend. Див. `fixtures/ASSUMPTIONS.md`.

## LIVE_READONLY

Показуються Pixhawk, EKF, АКБ, VESC, гальма, STOP, Inhibit, оптична навігація.
Статуси `UNKNOWN`, `UNAVAILABLE`, `STALE`, `FAULT` підписані явно.
Симуляційні значення DEMO не підставляються.

Заблоковано: RESET, ARM/DISARM, START, PAUSE, RESUME, CANCEL, RELEASE, APPLY,
SERVICE, зміна PWM, інженерні гальма, вибір місії для руху.
STOP лишається видимим як статус і на ровер не надсилається.

## DEMO

Повна працездатність DEMO збережена. Запуск як раніше через інтегрований стек
або `serve.py` з проксі на `127.0.0.1:5051`.

## Запуск LIVE_READONLY без Backend і без Pi

```powershell
cd C:\Users\user\UGV-Day30\ugv-beta1-hmi-live-readonly\hmi\beta1-frontend
python serve.py --host 127.0.0.1 --port 8766 --profile LIVE_READONLY --fixture nominal
```

Відкрийте: [http://127.0.0.1:8766/?profile=LIVE_READONLY](http://127.0.0.1:8766/?profile=LIVE_READONLY)

## Перевірки

```powershell
node --test hmi/beta1-frontend/tests/power-status.test.cjs
node --test hmi/beta1-frontend/tests/live-readonly.test.cjs
node --test hmi/beta1-frontend/tests/adapter-readonly.test.cjs
```

Скріншоти Sigma і запис перевірок: `docs/hmi-beta1-live-readonly/`.

## Межі

- Лише Frontend і локальний serve/fixtures.
- Backend, Owner, приводи, гальма і Pi не змінювались.
- `/api/beta1/owner/*` з Frontend як і раніше заборонено.
