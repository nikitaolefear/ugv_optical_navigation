# CURSOR | DAY 31

# Фінальна перевірка пакета `hmi-nginx-bind`

**Дата:** 2026-12-01 (після обіду)  
Нових функцій поза стійкістю DHCP/NM не додавалось. HTTPS, RBAC, auth, wlan0-only та ізоляція Owner API збережені.

| Перевірка | Результат |
|---|---|
| Повнота файлів | render, `nm_bind_event.py`, NM dispatcher + flock, systemd Requires, PUBLIC_ORIGIN, dhcpcd optional, TLS/DHCP docs, INSTALL-ROLLBACK, HMI-POST-RESTORE-ACCEPTANCE, SHA256SUMS, тести |
| Systemd dependencies | `Requires=`+`After=` bind на nginx і auth; `WantedBy=multi-user.target nginx.service` |
| Порядок запуску | network-online → bind render → nginx/auth |
| DHCP-клієнт на Pi | **NetworkManager active**; dhcpcd unit відсутній. Основний хук = NM dispatcher |
| Паралельні NM-події | `flock -w 60 /run/ugv-hmi-bind.lock`; повторні події з тією ж IP — `unchanged`, без restart |
| TLS SAN fail-closed | Так (renderer + nm_bind_event) |
| wlan0-only | Так; wg0/`0.0.0.0` відхилено / ignore |
| PUBLIC_ORIGIN sync | `/etc/ugv-hmi/public-origin.env` + UnsetEnvironment |
| Backup/rollback | `INSTALL-ROLLBACK.md` (включає `nm_bind_event.py` + lock) |
| DHCP reservation | `DHCP-RUIJIE.md` — MAC `2C:CF:67:AD:5D:F2` → `192.168.110.60` |
| TLS reissue тим самим CA | `TLS-STATUS.md` (CA private key поза Git/чатом) |
| Офлайн-тести | **19 OK** (`test_nm_dispatcher` + `test_render_ugv_hmi_bind`) |

**Висновок підготовки пакета:** READY для передачі Codex.  
**Install на Pi:** BLOCKED до DHCP reservation `.60` + TLS SAN `.60` + окремого допуску оператора на nginx (етап А Owner — окремий допуск).

КІНЕЦЬ ЗВІТУ CURSOR
