# CURSOR | DAY 31 — CHECKPOINT

**Дата і час:** 2026-12-01 (локально, перед обідом оператора)  
**Робоча директорія:** `C:\Users\user\UGV-Day30\wt`  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**SHA (буде оновлено після push цього блоку):** див. tip після commit нижче / remote

## Завершені завдання (блок 1 — nginx final)

- Фінальна перевірка `hmi-nginx-bind`
- Виявлено: DHCP через **NetworkManager**, не dhcpcd
- Додано NM dispatcher; dhcpcd hook лишився опційним
- Підтверджено systemd Requires, wlan0-only, TLS fail-closed, PUBLIC_ORIGIN, backup/rollback, DHCP/TLS docs

## Незавершені

- Картка оператора після обіду (блок 2)
- CURSOR-RESUME.md + повний backup branch (блоки 3–4)
- Install на Pi / recovery / фізика (Codex + оператор)

## Тести

`test_render_ugv_hmi_bind.py` — OK (lifecycle + NM)

## Блокери

1. DHCP reservation `.60` (оператор / Ruijie)  
2. TLS SAN `.60` (перевипуск тим самим CA)  
3. Codex install

## Наступна дія

Блок 2: `OPERATOR-AFTER-LUNCH-CARD.md` → commit/push → оновити цей checkpoint.

## Збережені матеріали (блок 1)

`DAY 31/patches/hmi-nginx-bind/*` включно з `ugv-hmi-bind-nm-dispatcher.sh`, `PACKAGE-FINAL.md`

КІНЕЦЬ CHECKPOINT

