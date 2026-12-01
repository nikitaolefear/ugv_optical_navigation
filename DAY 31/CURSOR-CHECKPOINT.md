# CURSOR | DAY 31 — CHECKPOINT

**Дата:** 2026-12-01 (HOLD→MANUAL аналіз)  
**WD:** `C:\Users\user\UGV-Day30\wt`  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**Tip:** звірити `git rev-parse HEAD` з origin  
**Codex tip (рев’ю):** `9ef4d65b8d29802ac3537fba7ea87082ef7f97f6`  
**Nginx пакет (без змін):** `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`

## Завершено

- Незалежний аналіз HOLD→MANUAL: `CURSOR-HOLD-MODE-REVIEW.md`
- STOP latch: незалежний від flight mode
- ELRS: не обов’язковий для WEB/AUTO; можливий вплив лише через FC MODE_CH
- Варіанти фіксу A–D без infinite HOLD loop; **код не змінювався** (дефект не підтверджено живо)
- Сценарій стабільності 30 хв: `CURSOR-DAY31-HOLD-STABILITY-ACCEPTANCE.md`
- Сукупний етап А для Б: **BLOCKED** до стійкого HOLD

## Блокери

1. Актуальний MANUAL на FC (Codex 15:59)
2. Потрібен read-only live `MODE_CH`/`MODE*`/`FS_*` (Codex)
3. DHCP/TLS/nginx — окремо; пакет READY

## Наступна дія

Codex: підтвердити/спростувати MODE_CH гіпотезу → оператор/допуск на param fix (варіант A) → одноразовий HOLD за потреби → 30 хв stability.  
Cursor: рев’ю опублікованої причини; nginx не чіпати.

## Pi

Змін з Cursor немає.

КІНЕЦЬ CHECKPOINT
