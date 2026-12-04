# Встановлення HMI GO/СТАРТ banner

**Commit патча:** `127c45b` (harden) · install verify нижче  
**Live:** встановлено 30.11.2026 ~19:47 Київ  
**Фізичний RELEASE / ARM / тяга:** не виконувались

## Хеші
| Файл | sha256 |
|---|---|
| owner_bridge.py | `f62201088ef44847fe7afc78e53ef563538bc7993b24711f191192247504aef8` |
| brake_test_phase.py | `4fd4041d017f4d48122ddaecf8ea0430809e39fff787fc3586718fff7fb614aa` |
| brakes.js | `656aa2cbc5e84bb9cabb2a13031625c30757fa81b0455248be70cecacbb0da83` |
| telemetry_bridge.py | `28f60e8a1b1aef48a36451b048f0e5c0b73d5f00a391afd1b14e447862d8d785` |
| recorder | `b853e9e8a67f56b5275679ba1250f61ecb5a33466c7cce960701871fb978596c` |

Cache-bust: `brakes.js?v=day30-hmi-go-banner`  
`node --check` brakes.js: **PASS** · перший рядок: `'use strict';`

## Owner / sock
Після restart — `Address already in use` на stale `backend.sock`; очищено й перезапущено.  
`ugv-hmi` / `ugv-hmi-auth`: **active**. Sock свіжий.

## HOLD
inhibit · DISARMED · custom_mode=4 · PWM 999/999 · stop_latch · movement_allowed=false · тяга закрита: **OK**

## GO gate (без фізичного RELEASE)
| Кейс | Результат |
|---|---|
| WAIT_START armed | `gate=BRAKE_TEST_GO_CLOSED`, APPLY available |
| missing JSON while armed | `BRAKE_TEST_PHASE_INVALID`, APPLY available |
| GO_OPEN fresh | GO gate null (інші HOLD blockers лишаються), APPLY available |
| stale GO_OPEN | `BRAKE_TEST_PHASE_INVALID`, APPLY available |
| clear | phase null, APPLY available |

`go-gate-live.json`: **PASS**

Lease 350 мс / RELEASE 15 с / запис 10 с — без змін. Фізичний тест не запущено.
