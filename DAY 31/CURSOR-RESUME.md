# CURSOR | DAY 31 — RESUME

| Поле | Значення |
|---|---|
| WD | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day31-web-manual-service` |
| Ключовий документ | `CURSOR-HOLD-MODE-REVIEW.md` |
| Codex | `9ef4d65` — Manual blocker; Stage B BLOCKED |
| Nginx пакет | `47160a8` (не чіпати) |

## Стан

- Історичний А 15:30 PASS; **актуальний сукупний А BLOCKED** (MANUAL 15:59).
- Провідна гіпотеза: FC `MODE_CH=8` + усі MODE=Manual + RC/ELRS край (потрібен live param proof).
- Owner/recovery не пише Manual. STOP latch незалежний. Патч коду не готувати без доказу.

## Далі

1. Codex read-only params mode/FS + телеметрія (не дублювати з Cursor).
2. Варіант A (params) за допуском → optional one-shot HOLD → 30 хв stability.
3. Лише потім Б / nginx за окремими допусками.

КІНЕЦЬ RESUME
