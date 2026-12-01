# CURSOR | DAY 31 — RESUME

| Поле | Значення |
|---|---|
| WD | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day31-web-manual-service` |
| Документ | `CURSOR-HOLD-MODE-REVIEW.md` |
| Codex | `9c4525d` — reboot→INITIAL_MODE=0; USB over-current кореляція OPEN |
| Nginx | `47160a8` не чіпати |

## Стан

Механізм MANUAL після А: **FC reboot**, не Owner. STOP був до reboot. Сукупний А / Б **BLOCKED** до стійкого HOLD після фізичної стабілізації USB/ЖК.

## Далі

1. Локалізація USB/живлення (одна зміна).  
2. Один HOLD за допуском.  
3. ≥30 хв stability (`CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md`).  
4. Потім окремо Б / nginx.

КІНЕЦЬ RESUME
