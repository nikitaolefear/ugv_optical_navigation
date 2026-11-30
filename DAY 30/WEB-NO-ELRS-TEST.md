# Фізичний WEB-тест без пульта ELRS

Передумова: `control-source-web` на Pi; READY без ELRS-health — PASS.  
Повний операторський лист: **`WEB-PHYSICAL-NO-ELRS.md`**.  
Цикл запису (без інжекції RELEASE): `web_no_elrs_physical_cycle.py`.

## Статус (30.11.2026 ~17:40 Київ)
- C/D ізоляція та фіксація: підтверджено оператором.
- ELRS: оператор повідомив **фізичне відключення**.
- Спостереження RC: кадри ще йдуть, але **CH3/CH8 заморожені** (1488/999) — типова failsafe/остання фіксація FC, не живе керування пультом.
- HOLD/DISARMED, APPLY-only, 999/999, inhibit, тяга закрита — OK.
- READY-зонд без RELEASE: **PASS** (`BENCH_READY`, `mode=WEB`, `ready_blocker=null`). Доказ: `ready-after-elrs-unplug.json`.
- Фізичний RELEASE→APPLY: **ваш час + окремий дозвіл**; скрипт `web_no_elrs_physical_cycle.py`; вікно WEB 15 с (lease 350 мс); 10 с запису; лист `WEB-PHYSICAL-NO-ELRS.md`.
- Патч вікна 3→15 с (лише isolated WEB): `patches/web-release-15s/` — **офлайн OK; на Pi не встановлено без окремого дозволу**.
