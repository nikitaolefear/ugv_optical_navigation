# CURSOR | DAY 31 — CHECKPOINT

**Дата:** 2026-12-01 (незалежне А + підготовка WEB HMI)  
**Робоча директорія:** `C:\Users\user\UGV-Day30\wt`  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**Tip:** звірити `git rev-parse HEAD` з origin (після pin цього файлу)  
**Пакет nginx/NM для Codex (install):** `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`  
**Codex Stage A протокол:** `a301bf3a23d37fd84f1a2ce67448852c501d370d`

## Завершено

- Етап А незалежно: **PASS** (`CURSOR-DAY31-STAGE-A-INDEPENDENT.md`)
- wlan0 down/noop ізоляція: **PASS**, без зміни логіки (`CURSOR-DAY31-WLAN0-DOWN-ISOLATION.md`)
- Сценарій Sigma HMI після nginx: READY docs
- Критерії етапу Б: READY docs
- Пакет `hmi-nginx-bind` READY (19+1 targeted tests)

## Незавершено / блокери для наступних кроків

- DHCP reservation `.60` (оператор), якщо ще не зроблено
- TLS SAN `.60` тим самим CA (signing host)
- Codex: install nginx bind (окремий допуск) → прогін Sigma
- Codex: етап Б після окремого допуску (`39075bad`)

## Наступна дія

Оператор/Codex: DHCP+TLS → install nginx з `47160a8…` → Sigma scenario.  
Етап Б лише після окремого допуску.

## Pi

Змін з Cursor немає (read-only).

КІНЕЦЬ CHECKPOINT
