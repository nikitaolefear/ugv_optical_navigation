# Встановлення brakes.js strict-fix

**Backup:** `/var/lib/ugv-day30-4e59f5a/brakes-js-strict-fix-backup-20261130T165759Z`  
**Script:** `install-brakes-js-strict-fix.sh` (містить обов’язковий `node --check`)  
**Owner/Lua/ELRS/таймери:** не змінювались.

## Хеш
`brakes.js` = `4a1349d696ef9e24adaa8a16ebaa0f4bf766a1bb623473991b89d9a601f69562`  
Перший рядок: `'use strict';`  
Cache-bust: `day30-hmi-timing-1827-strict-fix`

## Перевірки
| Перевірка | Результат |
|---|---|
| `node --check` payload + account/app/disarm/brakes | **OK** |
| HOLD/DISARMED 999/999 inhibit тяга закрита | **OK** |
| HTTPS/static після login (hash) | **OK** |
| Chromium: err=null, poll `/api/pixhawk/brakes/status`, APPLY on / RELEASE off | **OK** |
| RBAC: без `pixhawk.brakes` кнопки скрыті; з дозволом HOLD APPLY=yes RELEASE=blocked | **OK** |

Планшет: `OPERATOR-BRIEF-BRAKES-JS-FIX.md`. Фізичний тест не призначено.
