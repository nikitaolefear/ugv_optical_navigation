# Offline candidate — Owner service path для стендового Motor Test

Статус: **лише offline / candidate**. Live Owner **не** перемикався. RELEASE / STOP RESET / ARM / PARAM_SET **не** виконувались.

Мета: зафіксувати мінімальний наявний шлях виходу з `BRAKE_HOLD_ONLY` у штатний service без нової архітектури.

## Поточний live argv (зріз підготовки)

На boot `3a16863c-1c07-436b-8b0e-2325415dd751` Owner має:

- `--brake-hold-only` ← блокує RELEASE (`BRAKE_HOLD_ONLY`)
- немає `--isolated-brake-cycle` ← WEB `release_blocker=BRAKE_SERVICE_REQUIRED`
- `--externalnav-observe-only`
- `--first-motion-traction` (присутній у cmdline цього зрізу; для стендового MP Motor Test **не** є заміною Mission Planner і **не** вмикається цим файлом)
- `--functional-brake-boot-id 3a16863c-1c07-436b-8b0e-2325415dd751`

## Кандидат змін (НЕ застосовувати без допуску)

Для штатного WEB/service RELEASE після STOP RESET:

1. Прибрати `--brake-hold-only` **або** замінити профіль на isolated service.
2. Додати наявний selector, наприклад:
   - `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`
   - з актуальним `--functional-brake-boot-id <поточний boot>`
3. Зберегти sole serial `/dev/ttyACM1`, inhibit, ExternalNav observe-only, якщо TX не допущений окремо.
4. FC профіль (якщо readback покаже APPLY_ONLY/service mismatch) — лише окремим допуском PARAM_SET:
   - `UGVB_APPLY_ONLY=0`
   - `UGVB_SERVICE` згідно WEB-direct/service контракту Owner
5. Після проби — повернути HOLD-only / APPLY-only за погодженою процедурою повернення.

Цей файл **не** є ExecStart drop-in і **не** встановлює unit. Будь-яке live enable Owner argv — тільки після тексту допуску в `DAY 43/BENCH-MOTOR-TEST.md`.

## Чому STOP RESET обов’язковий окремо

Навіть після зняття `--brake-hold-only` штатний WEB RELEASE при `stop_latch=true` блокується як `BRAKE_STOP_RESET_REQUIRED`. Поки cutoff/`UGVSTOPC1` latched у Lua — RELEASE не знімає APPLY. Тому допуск має містити STOP RESET **перед** RELEASE.
