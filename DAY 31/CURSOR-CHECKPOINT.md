# CURSOR | DAY 31 — CHECKPOINT

**Дата і час:** 2026-12-01 (після обіду — NM dispatcher + пакет для Codex)  
**Робоча директорія:** `C:\Users\user\UGV-Day30\wt`  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**Backup lunch:** `backup/ugv-day31-20261201-cursor-lunch` @ `e1d92a7` (історичний)  
**Пакет nginx/NM для Codex:** `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`  
**Tip після pin checkpoint:** звірити `git rev-parse HEAD` з origin feature

## Завершені завдання

- WEB MANUAL / HMI / рев’ю Codex `39075bad`
- Приймальні документи + after-lunch card
- Stage A baseline (обід)
- **NM dispatcher:** `nm_bind_event.py` + flock + 11 сценаріїв / 19 offline tests OK
- **Пакет `hmi-nginx-bind` READY** (renderer, NM, systemd, SHA256SUMS, INSTALL/TLS/DHCP/HMI-POST-RESTORE)
- Незалежне приймання А: preflight PASS у Codex `0200ad5`; `ready=true` WAITING (sudo blocker)
- Локальний secure mirror `Documents\UGV-Day31-secure-20261201\`

## Незавершені

- DHCP reservation `.60` (оператор, Ruijie)
- TLS SAN `.60` тим самим CA (signing host; CA key не в репо)
- Codex: install recovery після sudo → `check_hold_only ready=true`
- Codex: install nginx bind (окремий допуск)
- Етапи Б/В/Г / оптика 2 м

## Тести

`test_nm_dispatcher.py` + `test_render_ugv_hmi_bind.py` → **19 OK**

## Блокери

DHCP `.60`, TLS SAN `.60`, sudo для Codex recovery install, окремі допуски nginx/Б

## Наступна конкретна дія

1. Оператор: Ruijie reservation MAC `2C:CF:67:AD:5D:F2` → `192.168.110.60`
2. Codex: вирішити sudo → Stage A install → опублікувати `check_hold_only`
3. Codex: взяти пакет SHA `47160a8…` після DHCP+TLS

## Збережені матеріали

GitHub DAY 31,  
`C:\Users\user\Documents\UGV-Day31-secure-20261201\` (MANIFEST-after-lunch-nm, без секретів)

**Pi:** змін з Cursor немає (read-only).

КІНЕЦЬ CHECKPOINT
