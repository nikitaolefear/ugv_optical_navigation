# CURSOR | DAY 31 — RESUME

## Координати

| Поле | Значення |
|---|---|
| WD | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day31-web-manual-service` |
| Пакет nginx/NM | `47160a88bf51e7c081a10396cd1f6af03c0cf3a5` |
| Codex А | `a301bf3` — recovery installed; Cursor незалежно **PASS** |
| Етап Б SHA | `39075bad` (окремий допуск) |

Звіряти: `git rev-parse HEAD` == `origin/feature/ugv-day31-web-manual-service`.

## Завершено

- Stage A незалежне PASS (`ready=true`, 11/11, фізичний APPLY L/R)
- NM down/noop isolation PASS (без дефекту)
- Документи Sigma HMI + Stage B acceptance

## Далі

1. DHCP `.60` + TLS SAN `.60`
2. Codex install nginx (`47160a8…`) → Sigma checklist
3. Окремий допуск → етап Б WEB MANUAL
4. В → Г → оптика за допусками

## Файли

1. `CURSOR-CHECKPOINT.md`
2. `CURSOR-DAY31-STAGE-A-INDEPENDENT.md`
3. `CURSOR-DAY31-WLAN0-DOWN-ISOLATION.md`
4. `CURSOR-DAY31-SIGMA-HMI-ACCEPTANCE.md`
5. `CURSOR-DAY31-STAGE-B-ACCEPTANCE.md`
6. `patches/hmi-nginx-bind/PACKAGE-FINAL.md`

КІНЕЦЬ RESUME
