# Тимчасові припущення LIVE_READONLY

Остаточний Backend-контракт Cursor №2 ще не готовий. Ці JSON — локальні fixtures
Frontend. Вони не читають Raspberry Pi, Pixhawk, VESC і не є LIVE-підключенням.

## Припущення

1. Знімок має ту саму форму, що `GET /api/beta1/state` DEMO: `transport`, `telemetry.data`, `power.*`.
2. Тимчасове значення `transport` = `LIVE_READONLY`, доки адаптер №2 не опублікує остаточне поле.
3. Джерела підсистем: `battery`, `vesc_c`, `vesc_d`, `pixhawk` (`mode`, `ekf3`, `heartbeat`),
   `externalnav`, `camera`, `safety` (`inhibit`, `stop`), `brakes`.
4. Статуси: `UNKNOWN`, `UNAVAILABLE`, `STALE`, `FAULT`, а також наявні `OK` / `IDLE` / `ACTIVE`.
5. Напруга VESC не замінює невідому АКБ.
6. `mechanical_state` гальм лишається `UNKNOWN`. PWM не доводить фізичний затиск.
7. Усі команди руху, ARM, RESET, гальм і PWM у цьому профілі заборонені.
8. STOP у LIVE_READONLY є лише відображенням стану.

Після появи адаптера Cursor №2 Frontend має читати той самий шар `UgvAdapter`
без зміни операторських розділів. Fixture можна замінити GET-only джерелом.
