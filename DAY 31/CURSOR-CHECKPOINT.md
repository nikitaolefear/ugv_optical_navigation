# CURSOR | DAY 31 — CHECKPOINT

**Дата і час:** 2026-12-01 (фінал резервування перед обідом)  
**Робоча директорія:** `C:\Users\user\UGV-Day30\wt`  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**Backup branch:** `backup/ugv-day31-20261201-cursor-lunch`  
**SHA:** звірити `git rev-parse HEAD` з origin feature і backup (після lunch push має збігатися)

## Завершені завдання

- WEB MANUAL / HMI / рев’ю Codex `39075bad`
- Приймальні документи + `OPERATOR-AFTER-LUNCH-CARD.md`
- Stage A baseline
- `hmi-nginx-bind` final (NM dispatcher + Requires)
- `CURSOR-RESUME.md` + локальний secure mirror
- Backup branch на GitHub

## Незавершені

- DHCP reservation `.60` (оператор)
- TLS SAN `.60` (Codex/CA)
- Install nginx / recovery / WEB MANUAL / фізика / оптика 2 м

## Тести

`test_render_ugv_hmi_bind.py` OK

## Блокери

DHCP `.60`, TLS SAN `.60`, допуски Codex/оператора

## Наступна конкретна дія

Оператор: Ruijie reservation (`DHCP-RUIJIE.md`). Після повернення: читати `CURSOR-RESUME.md`.

## Збережені матеріали

GitHub DAY 31 (49+ tracked), backup branch,  
`C:\Users\user\Documents\UGV-Day31-secure-20261201\` (MANIFEST + public-copies, без секретів)

КІНЕЦЬ CHECKPOINT
