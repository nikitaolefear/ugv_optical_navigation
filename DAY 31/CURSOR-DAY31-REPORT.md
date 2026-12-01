# CURSOR | DAY 31

**Дата:** 2026-12-01  
**Тема:** завершення підготовки WEB-інфраструктури (TLS / DHCP / reboot)  
**Пакет:** `DAY 31/patches/hmi-nginx-bind/`  
**Pi:** read-only з боку Cursor.

## Результати TLS

Свідок `/home/ugvs2/server.crt` (живий tls root-only — підтвердити SHA при install):

- SAN `192.168.110.60` — **немає**
- SAN `raspberrypi.local` — **немає**
- Лише `IP:192.168.110.59`
- Дія: 2026-11-13 → 2027-11-13 (строк ще ОКний)
- **Перевипуск потрібен** під `.60` тим самим UGV Local CA (планшет зберігає довіру до `/home/ugvs2/ugv-ca.crt`)
- Процедура: `TLS-STATUS.md` (без вимкнення verify, без ключів у GitHub)

## DHCP reservation (Ruijie)

Коротка інструкція: `DHCP-RUIJIE.md` — MAC `2C:CF:67:AD:5D:F2` → `192.168.110.60` на `192.168.110.1`. Cursor роутер не чіпає.

## Запуск після reboot

Виявлено недолік попередньої підготовки: лише `Before=` на oneshot **без** `Requires=` у nginx/auth не гарантує штатний ланцюг.  
Мінімальне офлайн-виправлення додано:

- `nginx.service.d` → Requires/After bind
- `ugv-hmi-auth.service.d` → Requires/After bind
- WantedBy включає `nginx.service`
- dhcpcd hook у `/lib/dhcpcd/dhcpcd-hooks/`

Повторна зміна DHCP: хук перерендерює; без SAN на нову IP — fail closed.

Офлайн-тести: **8 OK**.

## READY/BLOCKED щодо nginx

| Елемент | Статус |
|---|---|
| Пакет bind + lifecycle + docs/tests | **READY** |
| Встановлення на Pi | **BLOCKED** до: (1) DHCP reservation `.60`, (2) TLS SAN `.60`, (3) допуску Codex |

## Дії оператора

1. Ruijie: reservation MAC→`.60` (`DHCP-RUIJIE.md`).  
2. Забезпечити доступ Codex до CA private key для перевипуску server cert (`TLS-STATUS.md`).  
3. Не змінювати nginx самостійно; install — лише Codex.  
4. Після install: bookmark `https://192.168.110.60/`, CA на Sigma без змін якщо CA той самий.

КІНЕЦЬ ЗВІТУ CURSOR
