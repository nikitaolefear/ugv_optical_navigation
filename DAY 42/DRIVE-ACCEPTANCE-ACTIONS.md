# DAY42 — мінімальний список до practical drive acceptance

Перший ручний прогін не починати.
LIVE MOTION: BLOCKED.

1. Окремий допуск live persist STOP cutoff. Виконати `DAY 42/PERSIST-CUTOFF-PROCEDURE.md`. Без цього reboot знову втратить `/run` маркери.
2. Після persist deploy підтвердити HOLD/DISARMED, STOP latch, inhibit, APPLY 999/999, `UGVSTOPC1`, тяга заблокована.
3. Окремий допуск reboot persistence check. Після reboot cutoff лишається встановленим, тяга заблокована до пізнішого допуску руху.
4. Окремий допуск ізольованої перевірки реального output з фізично ізольованими C/D. Процедура: `DAY 42/ISOLATED-REAL-OUTPUT-CHECK.md`. На boot `b1efeac9-4748-4679-8426-54d46ab4f252` DISARMED stick/PWM етап завершено. DUTY_NOT_OBSERVED.
5. Підтвердити VESC duty ±0.02 на ізольованому стенді. PWM не є duty. Duty ще не спостерігався.
6. Лише після цих кроків готувати окремий допуск practical drive acceptance.
7. Перший ручний прогін не стартувати з цього списку.

Залишається забороненим до окремих допусків: ARM, RELEASE, STOP RESET, рух, PARAM_SET, `--first-motion-traction`, safety bypass.
Керування пультом називати SA/SB/SC/SD, лівий стік, правий стік.
