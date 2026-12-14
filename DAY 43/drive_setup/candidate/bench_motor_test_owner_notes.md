# Offline candidate — Owner service path для стендового Motor Test

Статус: **лише offline / candidate**. Live Owner **не** перемикався.  
STOP RESET / live enable service / PARAM_SET / RELEASE / Motor Test / ARM **не** виконувались.

Поточний крок: шлях до **одного RELEASE** (Motor Test ще заборонений).  
Потрібен окремий конкретний допуск на STOP RESET + service Owner + PARAM_SET UGVB + один RELEASE — текст у `DAY 43/BENCH-MOTOR-TEST.md` §7.

## Поточний live argv (зріз)

Boot `3a16863c-1c07-436b-8b0e-2325415dd751`, Owner PID `137684`, sole `/dev/ttyACM1`:

- `--brake-hold-only` ← `BRAKE_HOLD_ONLY`
- немає `--isolated-brake-cycle` ← `BRAKE_SERVICE_REQUIRED`
- `--externalnav-observe-only`
- `--observe-brake-pwm`
- `--functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751`
- `--first-motion-traction` (присутній; **не** замінює Mission Planner Motor Test)

## Що увімкнути / зняти для штатного service RELEASE

Після допуску, **без** обходу захистів:

1. **STOP RESET** штатним Owner (окремий live крок у допуску).
2. Зняти `--brake-hold-only`.
3. Увімкнути `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL` з актуальним boot id.
4. За потреби PARAM_SET (окремий рядок допуску): `UGVB_APPLY_ONLY=0`, `UGVB_SERVICE` для WEB MANUAL.
5. Переконатись, що cutoff/`UGVSTOPC1` більше не тримає APPLY поверх RELEASE.
6. Лише потім один WEB **RELEASE**.
7. Після проби — APPLY і повернення HOLD-only.

Кандидат drop-in (не встановлювати без допуску):  
`ugv-hmi.bench-service.conf.candidate`

Цей файл **не** є активним ExecStart drop-in. Live enable — тільки після тексту допуску в `DAY 43/BENCH-MOTOR-TEST.md`.
