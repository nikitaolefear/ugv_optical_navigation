# CURSOR | DAY 31

**Дата:** 2026-12-01  
**Тема:** відновлення доступності WEB HMI (nginx bind)  
**Гілка:** `feature/ugv-day31-web-manual-service`  
**Пакет:** `DAY 31/patches/hmi-nginx-bind/`  
**Pi:** без змін з боку Cursor (лише read-only діагностика).

## 1. Обране рішення та обґрунтування

**DHCP reservation** на роутері для MAC `wlan0` у `192.168.110.0/24` **плюс** рендерер, який прив’язує HTTPS лише до поточної IPv4 **wlan0** і синхронно оновлює `UGV_HMI_PUBLIC_ORIGIN`.

Відхилено: голу заміну `.59`→`.60`; `listen` на всіх інтерфейсах; канонічний доступ лише через `raspberrypi.local` без стабільного IP.  
Збережено: HTTPS, auth/RBAC/API protection, loopback Gunicorn, відсутність HMI на WireGuard `10.0.0.3`.

## 2. Змінені файли (підготовка в репозиторії)

- `DAY 31/patches/hmi-nginx-bind/render_ugv_hmi_bind.py`
- `DAY 31/patches/hmi-nginx-bind/test_render_ugv_hmi_bind.py`
- `DAY 31/patches/hmi-nginx-bind/ugv-hmi-nginx-bind.service`
- `DAY 31/patches/hmi-nginx-bind/zz-public-origin.conf`
- `DAY 31/patches/hmi-nginx-bind/ugv-hmi-bind-dhcpcd.sh`
- `DAY 31/patches/hmi-nginx-bind/INSTALL-ROLLBACK.md`
- `DAY 31/patches/hmi-nginx-bind/README.md`
- `DAY 31/patches/hmi-nginx-bind/IP59-DEPENDENCY-SCAN.md`
- `DAY 31/patches/hmi-nginx-bind/SHA256SUMS`
- `DAY 31/HMI-POST-RESTORE-ACCEPTANCE.md`

Живі файли на Pi **не** змінювались.

## 3. Результати тестів

`python -m unittest test_render_ugv_hmi_bind.py` — **7 OK**, зокрема сценарій повторної зміни DHCP `.59`→`.60`, відмову wg0/`10.0.0.3`, fail closed без SAN.

## 4. Мережеві обмеження після виправлення

443 лише на wlan0 LAN IP; backend `127.0.0.1:8083`; без `0.0.0.0`/wg0; Owner не експонується.

## 5. Встановлення та відкат

Див. `patches/hmi-nginx-bind/INSTALL-ROLLBACK.md`. Codex only. Перед стартом — TLS SAN для поточної IP.

## 6. READY/BLOCKED

| Предмет | Статус |
|---|---|
| Підготовка пакета / офлайн-тести | **READY** |
| Встановлення на Pi | **BLOCKED** до Codex + TLS SAN + DHCP reservation |
| Повне HMI-приймання | Після install і Owner А: `HMI-POST-RESTORE-ACCEPTANCE.md` |

## 7. GitHub

Гілка `feature/ugv-day31-web-manual-service` (tip — коміт зі збереженням цього пакета).

КІНЕЦЬ ЗВІТУ CURSOR
