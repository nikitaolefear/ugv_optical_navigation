# DAY44 — UGVTRACTN1 у GUIDED

База 94bb3672e8ca3b5157c50fbd20a539e8e1d0ea42. Owner profile, loop і transport узгоджено з GUIDED. Loop використовує режим із FC HEARTBEAT. Чинне рішення cutoff передається до оцінки профілю. SERVICE Lua перевіряє результат виклику set_steering_and_throttle, очищає команду й запускає штатний cutoff за false або exception. Командний clamp 0.02 і STOP без змін.

Офлайн пройшли перевірки узгодженості режиму та блокування для невідомого режиму, MANUAL, HOLD, STOP, inhibit і HOLD-only. Змінений Lua не перевірено на FC чи за допомогою Lua runtime.

Повний операторський допуск ще не реалізовано. Чинний cutoff допускає стан без відсікання лише за HOLD/DISARMED, а Lua latch стартує закритим. Через це новий GUIDED gate не відкриває тягу наявній конфігурації. Ненульовий запуск вимагає сумісного boot-bound дозволу Owner/Lua, який не знімає trusted inhibit і не перетворює відсутність STOP на дозвіл. Пакет до live встановлення не готовий. ARM, RELEASE, рух і зміни VESC не виконано.
