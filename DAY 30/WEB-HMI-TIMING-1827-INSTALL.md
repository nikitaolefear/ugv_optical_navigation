# Встановлення HMI+таймінг 1827 на Pi

**Commit:** `e4b6b28` (+ цей звіт)  
**Backup:** `/var/lib/ugv-day30-4e59f5a/web-hmi-timing-1827-backup-20261130T163855Z`  
**Фізичний RELEASE:** не виконувався. Фізичний тест: **не призначено** (очікує підтвердження планшета).

## Хеші (встановлено = payload)

| Компонент | SHA256 |
|---|---|
| bench_brake_link.py | `1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af` |
| owner_bridge.py | `ca6fd5701848db2475879db881165f2d23a95001d4532d30ba9220b720058d87` |
| brakes.js | `362c3b6be939d6a3c6f5091fa6c9d65b1ec21edb8c39ee4a9e81e3439dfa3697` |
| telemetry_bridge.py | `1b448256a41615aa6d21fb256f3bd8a06073fdbab53db0b693eee8ba2ff0053e` |
| web_no_elrs_physical_cycle.py | `185932847b11e7960675033de356a1139ca1746ab2b9e3520b1012f7d50ea295` |

Cache-bust: `brakes.js?v=day30-hmi-timing-1827` у `index.html`.

## Перевірки

| Перевірка | Результат |
|---|---|
| HOLD/DISARMED, 999/999, inhibit, тяга закрита | **OK** |
| BENCH_READY без ELRS / без RELEASE | **PASS** |
| HTTPS login `https://192.168.110.59/login` | **200**, CSRF field |
| JS після login (Flask path = той самий static) | hash збіг, маркери `releaseDisabledReason` / `setup_remaining_s` |
| Status unauth HTTPS | **401** |
| CSRF без токена на APPLY | **403** |
| HOLD disabled reasons | RELEASE=`BRAKE_SERVICE_REQUIRED`, APPLY=доступний |
| Owner↔HMI bridge live | `apply_available=true`, PWM APPLY |
| `setup_remaining_s` на BENCH_READY | **29.978 ≥ 20** |
| Після restore: STOP latch / inhibit / APPLY незалежно від RELEASE | **OK** |

Примітка: після `systemctl restart` був stale `backend.sock` (Address in use) — socket очищено, `ugv-hmi` знову **active**.

## Планшет
Див. `OPERATOR-BRIEF-HMI-TIMING-1827.md`. Фізичний цикл — лише після вашого підтвердження кнопок.
