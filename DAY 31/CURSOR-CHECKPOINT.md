# CURSOR | DAY 31 — CHECKPOINT

**Дата:** 2026-12-01 (HOLD→MANUAL + рев’ю Codex root cause)  
**WD:** `C:\Users\user\UGV-Day30\wt`  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**Tip:** звірити `git rev-parse HEAD` з origin  
**Codex:** `9c4525d` — `HOLD-MODE-ROOT-CAUSE.md`  
**Nginx пакет:** `47160a8` (без змін)

## Завершено

- `CURSOR-HOLD-MODE-REVIEW.md` — шляхи режиму, STOP, ELRS, варіанти фіксу
- Незалежне рев’ю Codex: механізм **ACCEPT** (FC reboot → `INITIAL_MODE=0` → MANUAL)
- USB over-current як точна першопричина reboot: **OPEN**
- Stability acceptance 30 хв готовий
- Сукупний етап А для Б: **BLOCKED**
- Код не змінювався

## Наступна дія

Оператор/Codex: варіант E (USB/кабель/ЖК, одна зміна) → один HOLD → ≥30 хв observe.

## Pi

Змін з Cursor немає.

КІНЕЦЬ CHECKPOINT
