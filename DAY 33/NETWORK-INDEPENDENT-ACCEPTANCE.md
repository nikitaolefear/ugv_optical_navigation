# CURSOR | DAY 33 — NETWORK INDEPENDENT ACCEPTANCE

**Дата:** 2026-12-03  
**Гілка:** `feature/ugv-day33-network-acceptance`  
**Після блоку SSH:** `df045d90fd5da1600bb8e2f18d3a6b36ffeb6d06`  
**Nginx/NM пакет (перевірений офлайн, 19 tests не повторювались):** `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`  
**Pi:** read-only. Роутер / DHCP / nginx / TLS **не** змінювались.

Статуси **розділені** — не зводити в один ONLINE.

---

## A. Окремі статуси досяжності

| Статус | Результат | Доказ |
|---|---|---|
| **Network reachable** | **PASS** | `raspberrypi.local` → A `192.168.110.60` (+ AAAA fe80…); ping/route `192.168.110.0/24` on-link з `192.168.110.7`; локальний LAN працює (зовнішній інтернет **не** потрібен для доступу до Pi) |
| **SSH server reachable** | **PASS** | TCP 22 на `192.168.110.60` і на `.local` — `TcpTestSucceeded=True`; Pi `ss` слухає `0.0.0.0:22` / `[::]:22` |
| **SSH authenticated** | **PASS** (операторський Windows) | BatchMode publickey; fingerprint `SHA256:P2jsLdDMsPhLyF9IF9+GKR1v3fd2gZcBk2KCnpCYFrM` (див. `WINDOWS-SSH-ACCEPTANCE.md`) |
| **HTTPS reachable** | **FAIL** | TCP 443 → `TcpTestSucceeded=False`; `systemctl is-active nginx` = **failed**; немає LISTEN `:443` |
| **WEB application reachable** | **FAIL** | HTTPS недоступний; HMI auth лише `127.0.0.1:8083` (немає публічного фронту без nginx) |

### Мережеві факти

| Параметр | Значення |
|---|---|
| Актуальна wlan0 IP | `192.168.110.60/24` (dynamic noprefixroute) |
| MAC wlan0 (ARP) | `2C-CF-67-AD-5D-F2` — збіг з каноном DHCP |
| `.59` в ARP | `86-97-84-1E-E4-95` (**інший** хост; не конфлікт з `.60`) |
| Конфлікт `.60` | **не виявлено** (один MAC Reachable) |
| Локальний маршрут | `192.168.110.0/24` On-link via `192.168.110.7`; default via `192.168.110.1` |
| Широке сканування | **не виконувалось** |
| DHCP/роутер | **не змінювались** |
| Доступ без зовнішнього інтернету | LAN Pi ↔ Windows — **так** (діагностика не вимагала WAN для SSH) |

---

## B. TLS TRUST (лише публічні сертифікати)

### B1. UGV Local CA (свідок Pi `/home/ugvs2/ugv-ca.crt`)

| Поле | Значення |
|---|---|
| Subject / Issuer | `CN=UGV Local CA` (self-signed) |
| SHA256 файлу (PEM) | `3c400dc67daac1d25f584ea68e4816e9d188bb79be1a153e9ea9071374f36934` |
| SHA256 DER (cert) | `F68C43550CC423DD4CACB072FE812EA534F14C7716A5180D4FD334BCF74F93AC` |
| Windows Thumbprint | `DCA70F0FB25A74F7B1B5C1132149C9B6143A56AF` |
| Validity | 2026-11-13 → 2036-11-10 (чинний) |
| У Windows trust stores (CurrentUser/LocalMachine Root+CA) | **НЕ ЗНАЙДЕНО** |

**TLS trust на цьому Windows ПК:** **NOT TRUSTED** (CA не імпортовано).  
Автоматичне встановлення CA **не виконувалось**.

### B2. Leaf свідок `/home/ugvs2/server.crt`

| Поле | Значення |
|---|---|
| SHA256 файлу | `ac46865e848efc1319c1a992a4fd2a4cb071232e1ae525a3fc97943fd6522d4a` |
| SAN | **лише** `IP Address:192.168.110.59` |
| SAN `.60` / `raspberrypi.local` | **немає** |
| Validity | 2026-11-13 → 2027-11-13 (строк OK) |
| SHA256 fingerprint | `E0:A9:F2:B1:3E:26:93:BE:AE:7F:C2:E3:F0:0F:6D:78:E0:08:FE:F8:5A:D6:38:4B:9F:70:34:58:70:4F:9D:02` |
| Відповідність поточній IP | **FAIL** (wlan0 = `.60`, SAN = `.59`) |

### B3. HTTPS chain перевірка

**Неможлива end-to-end:** порт 443 не слухає.  
Навіть після підйому nginx з поточним leaf — ім’я/IP `.60` **не** пройде SAN без перевипуску.  
`--insecure` / ігнорування TLS **не** є критерієм PASS.

Публічна копія CA (без private key):  
`C:\Users\user\Documents\UGV-Day33-secure-20261203\ugv-ca.crt`

### B4. Інструкція перевірки довіри на Sigma A1035

**Не встановлювати новий CA автоматично з Cursor.** Лише перевірка оператором на планшеті:

1. Переконатись, що планшет у тій самій LAN (`192.168.110.0/24`), **без** вимоги WAN для HMI.
2. Після відновлення HTTPS відкрити **лише** `https://192.168.110.60/` (не `.59`).
3. Очікування при вже імпортованому **тому самому** UGV Local CA:
   - немає попередження «невідомий ЦС»;
   - ланцюг завершується на `CN=UGV Local CA`;
   - сертифікат сервера містить SAN `IP:192.168.110.60`.
4. Якщо браузер показує помилку довіри:
   - звірити SHA256 PEM CA на планшеті з `3c400dc6…f36934`;
   - **не** натискати «Advanced → proceed insecure»;
   - імпорт CA — **лише** ручний крок оператора з публічного `ugv-ca.crt`, окремим допуском.
5. Якщо issuer інший після reissue — **новий** CA-профіль потрібен; якщо той самий CA — повторний імпорт не потрібен.
6. Offline-тест: увімкнути airplane/вимкнути мобільні дані; HMI має лишатись довіреним локально.

---

## C. Незалежне приймання плану nginx recovery (`47160a8`)

Пакет: `DAY 31/patches/hmi-nginx-bind` @ commit `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`.  
19 офлайн-тестів **не** повторювались (вже прийняті в пакеті).

| Критерій | Оцінка | Коментар |
|---|---|---|
| Відповідність поточній wlan0 IP | **OK** (ціль `.60` = факт) | `ip -4` → `192.168.110.60` |
| DHCP reservation | **UNKNOWN / оператор** | MAC у ARP збігається з каноном; факт reservation на Ruijie **не** підтверджено без змін роутера |
| TLS SAN | **BLOCKER** | Leaf SAN лише `.59`; renderer fail-closed без `.60` |
| Відсутність bind до wg0 | **OK** (дизайн пакета) | wlan0-only; `0.0.0.0`/`wg0` reject |
| Сумісність із NetworkManager | **OK** | NM dispatcher + flock; dhcpcd optional |
| Необхідність перезапуску Owner | **не потрібен** для bind-пакета | INSTALL чіпає nginx + `ugv-hmi-auth`, не Owner/`ugv-hmi` motion path |
| Коректність rollback | **OK** (документовано) | `INSTALL-ROLLBACK.md` — disable unit, restore conf, stop/restart nginx |
| Втручання в Stage B | **немає** | Пакет nginx/NM окремий від Stage B pin `58236aa` |

### Вердикт плану

| Рівень | Статус |
|---|---|
| Офлайн пакет / план | **READY** (зміст `PACKAGE-FINAL.md` узгоджений з поточною IP `.60` і NM) |
| Допуск на install зараз | **BLOCKED** |

**Блокери install:**

1. TLS SAN reissue на `IP:192.168.110.60` (тим самим UGV Local CA; CA private key лише на signing host).  
2. Підтвердження DHCP reservation MAC `2C:CF:67:AD:5D:F2` → `.60` оператором (`DHCP-RUIJIE.md`).  
3. Окремий допуск оператора на вікно nginx/auth (без Stage B install, без Owner restart з Cursor).

Codex може виконувати актуальний preflight/підготовку; Cursor **не** встановлює nginx/TLS.

---

## D. Зведення

| Пункт | Статус |
|---|---|
| Network reachable | PASS |
| SSH server reachable | PASS |
| SSH authenticated | PASS (operator Windows) |
| HTTPS reachable | FAIL |
| WEB application reachable | FAIL |
| Windows TLS trust UGV CA | NOT PRESENT |
| Leaf SAN vs `.60` | MISMATCH |
| nginx plan independent acceptance | **BLOCKED** (install); package **READY** |

КІНЕЦЬ NETWORK-INDEPENDENT-ACCEPTANCE
