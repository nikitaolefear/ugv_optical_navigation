# CURSOR | DAY 33 — Read-only TLS і мережа (операторський Windows)

**Гілка:** `feature/ugv-day33-tls-network-readonly`  
**База:** `fdda7d75c5187fd21c3ed501520e749df1c5c884`  
**Матеріали Codex:** `TLS-RECOVERY.md` / `NETWORK-RECOVERY-PREFLIGHT.md` у лінії `44abc9a` (`origin/codex/day33-network-recovery`)  
**Межі:** лише читання; без Ruijie/NM/nginx/auth/trust/serial/Pixhawk; без приватних ключів.

## Активний HMI server-блок (налаштований)

Джерело: `/etc/nginx/conf.d/ugv-hmi.conf` (єдиний conf.d HMI).

| Поле | Значення |
|---|---|
| listen | `192.168.110.59:443 ssl` |
| server_name | `192.168.110.59` |
| ssl_certificate | `/etc/ugv-hmi/tls/server.crt` |
| ssl_certificate_key | `/etc/ugv-hmi/tls/server.key` *(шлях лише; вміст не читався)* |
| proxy | `127.0.0.1:8083` |

Живий leaf з `/etc/ugv-hmi/tls/server.crt`: **UNKNOWN** (`tls/` root-only; `sudo -n` → password required; штатне локальне підтвердження оператора з цього сеансу недоступне).

## Публічний свідок `~/server.crt` (не live path)

| Поле | Значення |
|---|---|
| SHA256 файлу | `ac46865e848efc1319c1a992a4fd2a4cb071232e1ae525a3fc97943fd6522d4a` |
| SHA256 fingerprint | `E0:A9:F2:B1:3E:26:93:BE:AE:7F:C2:E3:F0:0F:6D:78:E0:08:FE:F8:5A:D6:38:4B:9F:70:34:58:70:4F:9D:02` |
| Issuer | `CN=UGV Local CA` |
| Subject | `CN=192.168.110.59` |
| Validity | 2026-11-13 12:18:51 UTC → 2027-11-13 12:18:51 UTC |
| IP SAN `192.168.110.60` | **немає** (лише `.59`) |
| DNS SAN `raspberrypi.local` | **немає** |
| Збіг із попереднім звітом Cursor | **так** (файл SHA + fingerprint з `34:58`) |
| Збіг із Codex `TLS-RECOVERY.md` | **так** (свідок; live = UNKNOWN там само) |

Наскрізна TLS-перевірка :443: **BLOCKED** (порт закритий; nginx failed).

## Мережа / сервіси

| Параметр | Факт |
|---|---|
| wlan0 IPv4 | `192.168.110.60/24` (dynamic) |
| wlan0 MAC | `2c:cf:67:ad:5d:f2` |
| nginx | **failed** — `bind() to 192.168.110.59:443` EADDRNOTAVAIL |
| ugv-hmi-auth | **active** |
| ugv-command-gateway | **active** |
| ugv-hmi (Owner) | **active** |
| `UGV_HMI_PUBLIC_ORIGIN` | `https://192.168.110.59` |
| DHCP | оренда підтверджена (`.60` на wlan0); **reservation UNKNOWN** (немає підтвердження з UI Ruijie в цій сесії) |

## Довіра UGV Local CA

| Клієнт | Статус |
|---|---|
| Windows | **NOT PRESENT** у Root/CA stores (публічний CA SHA256 PEM `3c400dc6…f36934`) |
| Sigma A1035 | **UNKNOWN** (планшет недоступний у цій сесії) |

## Перевипуск (якщо SAN `.60` відсутній)

Підписант за `TLS-RECOVERY.md`: **оператор на захищеному signing host чинного UGV Local CA** (конкретний host/доступ — підтвердити).  
Потрібний **окремий дозвіл** на: (1) CSR/новий server key поза Git, (2) підпис CA, (3) встановлення leaf/key на Pi — **після** reservation confirm. Підпис/встановлення з Cursor **не** виконувались.

## Таблиця

| Перевірка | Результат | Доказ | Наступна дія |
|---|---|---|---|
| Активний server-блок HMI | `listen 192.168.110.59:443 ssl` | `/etc/nginx/conf.d/ugv-hmi.conf` | Після TLS+DHCP — bind/renderer на `.60` (`47160a8`) за допуском Codex |
| Шлях `ssl_certificate` | `/etc/ugv-hmi/tls/server.crt` | той самий conf | Не читати key; після допуску звірити live leaf через `sudo openssl` на консолі Pi |
| Живий leaf (налаштований шлях) | **UNKNOWN** | root `0700` tls; sudo password | Оператор: локальне `sudo openssl x509 …` на live path |
| Свідок leaf fingerprint | `…9F:70:34:58:70:4F:9D:02` | `~/server.crt` | Порівняти з live після sudo |
| Issuer / validity свідка | UGV Local CA; до 2027-11-13 | openssl на свідку | — |
| IP SAN `.60` | **немає** | SAN лише `.59` | Окремий дозвіл на reissue у підписанта UGV Local CA |
| DNS SAN `raspberrypi.local` | **немає** | свідок | Опційно в CSR після окремого допуску; базово достатньо IP `.60` |
| TLS E2E на :443 | **BLOCKED** | TCP 443 false; nginx failed | Після SAN+bind+start nginx |
| wlan0 IPv4/MAC | `.60` / `2c:cf:67:ad:5d:f2` | `ip` / sysfs | — |
| nginx / auth / gateway | failed / active / active | systemctl | Не рестартити Owner заради мережі |
| `PUBLIC_ORIGIN` | `https://192.168.110.59` | Environment auth unit | Оновити до `.60` лише з пакетом bind / допуском |
| DHCP reservation | оренда OK, reservation **UNKNOWN** | немає UI Ruijie confirm | Оператор: Static IP MAC→`.60` у Ruijie |
| Trust Windows | CA **not present** | cert stores | Імпорт публічного `ugv-ca.crt` лише за допуском |
| Trust Sigma | **UNKNOWN** | планшет недоступний | Перевірити після HTTPS restore |

## Pi

Змін конфігурації з Cursor немає.

КІНЕЦЬ
