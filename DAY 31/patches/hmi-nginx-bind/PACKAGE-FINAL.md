# CURSOR | DAY 31

# Фінальна перевірка пакета `hmi-nginx-bind`

**Дата:** 2026-12-01  
Нових функцій поза виправленням DHCP-клієнта не додавалось.

| Перевірка | Результат |
|---|---|
| Повнота файлів | render, systemd unit, nginx/auth Requires drop-ins, PUBLIC_ORIGIN drop-in, NM dispatcher, dhcpcd optional, TLS/DHCP docs, install/rollback, SHA256SUMS, tests |
| Systemd dependencies | `Requires=`+`After=` bind на nginx і auth; `WantedBy=multi-user.target nginx.service` |
| Порядок запуску | network-online → bind render → nginx/auth |
| DHCP-клієнт на Pi | **NetworkManager active**; dhcpcd unit відсутній. Основний хук = NM dispatcher |
| TLS SAN fail-closed | Так (renderer) |
| wlan0-only | Так; wg0/`0.0.0.0` відхилено |
| PUBLIC_ORIGIN sync | `/etc/ugv-hmi/public-origin.env` + UnsetEnvironment |
| Backup/rollback | `INSTALL-ROLLBACK.md` |
| DHCP reservation | `DHCP-RUIJIE.md` |
| TLS reissue тим самим CA | `TLS-STATUS.md` (без приватних ключів у репо) |
| Офлайн-тести | 8+ OK після оновлення lifecycle/NM |

**Висновок підготовки пакета:** READY.  
**Install на Pi:** BLOCKED до DHCP `.60` + TLS SAN `.60` + допуск Codex.

КІНЕЦЬ ЗВІТУ CURSOR
