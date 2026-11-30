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
- Патч вікна 3→15 с (**встановлено** 8cfc46e; READY PASS; RELEASE очікує ваш час). Див. WEB-RELEASE-15S-INSTALL.md.
- Фізичний цикл 18:05 Київ: **INCONCLUSIVE** (RELEASE ~18:05:05, PWM лишився 999/999). Див. WEB-PHYSICAL-RESULT-1805.md.
- Фікс fail-1805 встановлено (`9996bfa` / `ca747f4`); READY PASS.
- Фізичний цикл 18:27 Київ: **INCONCLUSIVE** — BENCH_READY на СТАРТ; **немає** HMI/Owner RELEASE; PWM лише 999/999; термінал `BENCH_WINDOW_EXPIRED` від `setup_s=30` (≈GO+8 с). Оператор: кнопки RELEASE/APPLY неактивні. Див. WEB-PHYSICAL-RESULT-1827.md.
- Патч HMI+таймінг **встановлено** на Pi (`WEB-HMI-TIMING-1827-INSTALL.md`). READY PASS; `setup_remaining` на READY ≈30 с.
- Планшет-перевірка: **FAIL** через `SyntaxError` у `brakes.js` (`WEB-HMI-TABLET-FAIL-DIAG.md`).
- Strict-fix **встановлено** на Pi (`WEB-BRAKES-JS-STRICT-FIX-INSTALL.md`); `node --check` у інсталері. Повторна перевірка планшета: **PASS** (оператор, повторний вхід).
- Фізичний цикл 19:12 Київ: **INCONCLUSIVE** — BENCH_READY на СТАРТ (`setup≈22 с`, `release_blocker=null`); **немає** HMI RELEASE у audit / Owner BENCH_RELEASE; PWM лише 999/999; термінал `BENCH_WINDOW_EXPIRED` (setup ~GO+22.6 с); пізній HMI APPLY о 19:12:25 після FINISHED. Див. `WEB-PHYSICAL-RESULT-1912.md`.
