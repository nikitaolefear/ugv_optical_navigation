# CURSOR | DAY 30 — планшет HMI FAIL після bec38fb

**Вердикт:** корінь у **зламаному `brakes.js`**, не в ELRS/Lua/таймерах Owner.

## Симптоми планшета (оператор)
CONNECTION/DISARMED/HOLD OK · SERVO UNKNOWN · джерело/дозвіл «Невідомо» · APPLY+RELEASE неактивні · немає нових текстів/таймера · superadmin.

## Докази nginx (планшет `192.168.110.178`)
| Час UTC | Факт |
|---|---|
| 16:10 / 16:23 | `GET /api/pixhawk/brakes/status` **200** (модуль ще жив) |
| 16:23:33→ | Після reload: багато `GET /static/brakes.js` **200**, **немає** `brakes/status` |
| 16:45 (після install) | Знову лише `brakes.js` 200 ×3, далі лише `/api/telemetry` + `/api/status` |
| Зараз | Телеметрія 200; опитування гальм з планшета **відсутнє** |

Висновок: скрипт гальм **не стартує** (немає poll), тоді як `app.js` телеметрія працює.

## Першопричина (відтворено headless Chromium на Pi)

Живий файл `/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js` починається так:

```text
use strict';
```

байти: `75 73 65 20 73 74 72 69 63 74 27 3b` — **немає відкриваючої лапки** перед `use`.

Chromium:

```json
{"err":"Uncaught SyntaxError: Unexpected identifier 'strict'",
 "command":"UNKNOWN","mode":"Невідомо",
 "applyDisabled":true,"releaseDisabled":true}
```

Це **точно** UI планшета: HTML-дефолти, кнопки disabled, блокер порожній.

## Другий фактор (права, не SyntaxError)

Ролі `superadmin` / `admin` у `access_control.py` **свідомо без** `pixhawk.brakes` / `pixhawk.disarm`.

Користувач `mykyta` = `superadmin` → у шаблоні **немає** кнопок APPLY/RELEASE (`can('pixhawk.brakes')` = false).  
Навіть після ремонту JS для сервісного тесту потрібен обліковий запис/роль із **`pixhawk.brakes`** (через Access UI), без обходу гейтів.

`GET /api/pixhawk/brakes/status` для superadmin все одно 200 зі `status.view`, але з `release_blocker=BRAKE_PERMISSION_REQUIRED`, `apply_available=false`.

## Що не є причиною цього FAIL
- ELRS / Lua / setup timer Owner (серверні READY/setup перевірки лишаються валідними окремо)
- CSRF (телеметрія/сесія живі)
- «Планшет не тягне ?v=…» як єдиний фактор: навіть з новим bust файл на диску синтаксично мертвий

## Підготовлений фікс (НЕ встановлено на live)

У payload: `'use strict';` + діагностичний рядок `brake-diag` (версія JS / HTTP / помилка / останній OK) + `Object.prototype.hasOwnProperty` + fallback abort без `AbortSignal.timeout`.

Live `/opt/.../brakes.js` **ще зламаний** до окремого погодження re-install.

## Планшет після фіксу (очікування)
1. Hard refresh.  
2. Побачити рядок `JS day30-hmi-timing-1827+strict-fix · HTTP 200 · …`.  
3. SERVO APPLY (999/999), режим Неактивний, причини RELEASE окремо.  
4. Увійти під роллю з `pixhawk.brakes` для активної кнопки APPLY.
