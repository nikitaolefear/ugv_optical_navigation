# CURSOR | DAY 31

# Незалежне приймання етапу А

**Джерело:** GitHub `codex/day31-brakes-integration`  
**SHA протоколу:** `a301bf3a23d37fd84f1a2ce67448852c501d370d`  
(`Record successful HOLD-only recovery and technical acceptance`).  
Cursor **не** повторював живу діагностику на Pi.

## Матриця приймання

| Критерій | Доказ у протоколі Codex / оператора | Вердикт |
|---|---|---|
| `check_hold_only.py` → `ready=true` | JSON verifier після старту Owner | PASS |
| 11/11 перевірок | Усі ключі `checks` = true | PASS |
| Owner active | PID 11354, active | PASS |
| Єдиний власник serial | ttyACM1 лише Owner; ttyACM0 вільний | PASS |
| HOLD/DISARMED | Owner heartbeat + pre-start snapshot | PASS |
| APPLY-only | `fc_apply_only=true`; PWM 999/999 команда | PASS |
| RELEASE blocked | `release_blocked`, STOP latched, RESET недоступний | PASS |
| `movement_allowed=false` | `movement_blocked=true` | PASS |
| `tx_enabled=false` | `externalnav_tx_off` (TX off, sent=0) | PASS |
| Inhibit | `inhibit_present=true`, довірений | PASS |
| Фізичний APPLY L/R після install | Оператор підтвердив окремо ліве й праве (цей допуск Cursor) | PASS |

## Обмеження readback параметрів FC

Базовий Owner **не публікує** `UGVB_APPLY_ONLY` / `UGVB_SERVICE` у своєму API.  
Codex зчитав їх **виключним readback безпосередньо перед запуском Owner** і передав у verifier як `operator_apply_only_readback=1` (SERVICE=0 з того ж знімка). Параметри й режим після старту не змінювали.

**Оцінка Cursor:** це **схвалений шлях** `check_hold_only` (не обхід воріт). Обмеження зафіксоване, **не** знижує вердикт до FAIL/BLOCKED за наявності `ready=true` і фізичного APPLY.

## Незалежний вердикт

# **PASS**

Етап А прийнято незалежно. Етап Б і nginx лишаються **поза** цим вердиктом і потребують окремих допусків.

КІНЕЦЬ ЗВІТУ CURSOR
