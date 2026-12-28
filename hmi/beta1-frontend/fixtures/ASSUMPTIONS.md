# Локальні fixtures LIVE_READONLY

Ці JSON потрібні лише для локальних перевірок UI без Backend.
Вони не читають Raspberry Pi, Pixhawk, VESC і не є LIVE-підключенням.
Робочий LIVE_READONLY читає Backend `/api/beta1`.

## Припущення fixtures

1. Знімок має ту саму форму, що `GET /api/beta1/state`.
2. `transport` = `LIVE_READONLY`.
3. Джерела підсистем: `battery`, `vesc_c`, `vesc_d`, `pixhawk`, `externalnav`, `camera`, `safety`, `brakes`.
4. Статуси: `UNKNOWN`, `UNAVAILABLE`, `STALE`, `FAULT`.
5. Напруга VESC не замінює невідому АКБ.
6. `mechanical_state` гальм лишається `UNKNOWN`. PWM не доводить фізичний затиск.
7. Усі команди, включно зі STOP, заборонені.
8. STOP є лише відображенням стану.
