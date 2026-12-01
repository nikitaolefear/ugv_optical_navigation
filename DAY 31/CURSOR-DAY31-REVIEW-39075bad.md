# CURSOR | DAY 31

**Дата:** 2026-12-01  
**Пакет:** `codex/day31-brakes-integration` `39075badf294bf0a9a232ee3a36bbdd5eb5ae228`  
**База порівняння:** `f136b4945ab0b4a597a4a5f9299ddeae1358ab51`  
**HMI база:** `3202f9a` (+ точкові підсилення в `brakes.js`)  
**Висновок:** READY для етапу Б після успішного етапу А та окремого допуску оператора  
**На Raspberry Pi змін не вносилось.**

## Diff відносно `f136b49` (цільове)

| Зміна | Оцінка |
|---|---|
| Інтеграція HMI `3202f9a` + `hmi-status.patch` на `telemetry_bridge.py` | OK |
| `brakes.js` hash `7f7bd724…868675` = PREFLIGHT candidate | OK |
| `hmi_web_manual.py` байт-ідентичний `3202f9a` | OK |
| Recovery (`start_hold_only.py`, drop-in, `check_hold_only.py`) | Без змін vs `f136b49` |
| `bundle.require_recovery()` | Збережено |
| `PRACTICAL-START.md` етапи А/Б | Узгоджено з Cursor gates |
| Owner/Pixhawk/Lua/RC arbiter поза HMI overlay | Не змінювались у цьому diff |

## Контрольний список

| # | Питання | Результат |
|---|---|---|
| 1 | Повнота HMI `3202f9a` | Так. Bridge віддає `owner_available`, `pixhawk_available`, `telemetry_fresh`, `movement_allowed`, `traction_readiness`, `physical_drive_interlocked`. JS читає boolean `owner_available` і `telemetry_fresh` |
| 2 | Індикація WEB / Owner / Pixhawk / свіжість | Розділені. Owner down не стверджує Pixhawk. Свіжість за `telemetry_fresh` + PWM |
| 3 | Непідтверджена фізична ізоляція | Немає «Тяга ізольована». Ізоляція лише при `physical_drive_interlocked is True`. Програмний блок ≠ фізика |
| 4 | Блокування RELEASE | Збережено: diagnostic armed, blocker, stale telemetry, `pixhawk_available === false`, Owner down → `dropGrant` |
| 5 | STOP/APPLY priority і lease 350 мс | `web_manual_link.py` без змін у цьому SHA: lease 350 мс успадковано (`LEASE = .350`), APPLY/STOP/втрата permit → HOLD |
| 6 | Автоматичний RELEASE | Немає на `online`/`pageshow`/refresh. `dropGrant` при втраті сервера/Owner. Restored KEEP не відпускає |
| 7 | HOLD-only recovery | Файли й SHA ідентичні `f136b49`; install вимагає живий recovery |
| 8 | Перший запуск APPLY-only | README + PRACTICAL-START: HOLD-only/observe-only, `UGVB_APPLY_ONLY=1`, профіль 3 / `VESC_ISOLATED_WEB_MANUAL` поза першим стартом |
| 9 | Діагностичний профіль 2 | Контракт і Lua: `UGVB_SERVICE=2` з вікном 15 с лишається окремим |
| 10 | Блокування незалежного RC і тяги | WEB MANUAL ігнорує ELRS/CH8; traction 0; RC-стенд не в FC-кандидат; PRACTICAL-START: незалежний RC заблокований |
| 11 | Контрольні суми | `PREFLIGHT-SHA256SUMS` оновлено; `brakes.js` і `telemetry_bridge` candidate збігаються з очікуваними записами |

## Ціліові тести (локально на витягу `39075bad`)

- `test_hmi_bridge.py` — 4 OK  
- `test_hmi_web_manual.py` — 5 OK  

Повний набір 28 регресій Codex на цій машині не повторювався (`pymavlink` / Pi Owner payload відсутні). Незмінені recovery/launcher тести відносно READY `f136b49` не переганялись.

## Дефекти HMI

Обидва закриті: розділення доступності + відсутність фальшивої «Тяга ізольована» / фізичної ізоляції без факту.

КІНЕЦЬ ЗВІТУ CURSOR
