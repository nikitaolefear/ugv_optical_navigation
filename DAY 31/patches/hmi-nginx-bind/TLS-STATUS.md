# CURSOR | DAY 31

# Стан HTTPS-сертифіката HMI

**Дата перевірки:** 2026-12-01  
**Джерело:** `/home/ugvs2/server.crt` (свідок від 2026-11-13 12:19 UTC, одночасно з `ugv-ca.crt`).  
Живий `/etc/ugv-hmi/tls/server.crt` root-only (`0700`); без sudo не прочитано. Перед встановленням Codex звіряє SHA живого файлу з цим свідком.

## Фактичний вміст свідка

| Поле | Значення |
|---|---|
| Subject | `CN=192.168.110.59` |
| Issuer | `CN=UGV Local CA` |
| SAN | **лише** `IP Address:192.168.110.59` |
| SAN `192.168.110.60` | **немає** |
| SAN `raspberrypi.local` | **немає** |
| notBefore | 2026-11-13 12:18:51 GMT |
| notAfter | 2027-11-13 12:18:51 GMT |
| SHA256 fingerprint | `E0:A9:F2:B1:3E:26:93:BE:AE:7F:C2:E3:F0:0F:6D:78:E0:08:FE:F8:5A:D6:38:4B:9F:70:4F:9D:02` |
| SHA256 файлу | `ac46865e848efc1319c1a992a4fd2a4cb071232e1ae525a3fc97943fd6522d4a` |

## Чи потрібне перевипускання

**Так.** Рендерер bind і NM dispatcher fail-closed без IP SAN для поточної wlan0 (`192.168.110.60`). Строк дії ще валідний (~1 рік), але SAN не покриває нову адресу.

## Безпечна процедура перевипуску тим самим UGV Local CA

**Канон:** приватний ключ CA лишається лише в захищеному середовищі підписання.  
**Заборонено:** передавати CA private key через чат, GitHub, журнали, скоуп Cursor/Codex, або класти його в репозиторій / на Pi «для зручності».

### Ролі

| Крок | Хто | Де |
|---|---|---|
| CSR + новий `server.key` | Codex/оператор | Pi або ізольований signing host |
| Підпис CSR ключем CA | Оператор на захищеному signing host | **лише** там, де вже зберігається CA key |
| Встановлення `server.crt`/`server.key` | Codex після допуску | `/etc/ugv-hmi/tls/` на Pi |
| Імпорт нового CA на планшет | — | **не потрібно**, якщо issuer той самий UGV Local CA |

### Порядок

1. Після DHCP reservation підтвердити цільову IP: `192.168.110.60`.
2. Згенерувати новий server key + CSR з SAN `IP:192.168.110.60` (опційно `DNS:raspberrypi.local`).
3. Перенести **лише CSR** (не CA key) на signing host.
4. Підписати CSR чинним UGV Local CA (`ugv-ca.crt` + CA private key на signing host).
5. Повернути на Pi лише `server.crt` (+ новий `server.key`, якщо генерували на Pi).
6. Backup попередніх `/etc/ugv-hmi/tls/server.{crt,key}` поза репо.
7. Встановити файли: key `0600` root, crt читається nginx.
8. `openssl verify -CAfile /path/to/ugv-ca.crt /etc/ugv-hmi/tls/server.crt`
9. Перевірити SAN містить `192.168.110.60`.
10. Не вимикати перевірку клієнта/браузера, не використовувати `--insecure` у штатних перевірках.

Приклад генерації CSR (ключі лишаються поза репозиторієм):

```sh
openssl req -new -newkey rsa:2048 -nodes \
  -keyout server.key -out server.csr \
  -subj '/CN=192.168.110.60' \
  -addext 'subjectAltName=IP:192.168.110.60,DNS:raspberrypi.local'
# Підпис виконується ТІЛЬКИ на signing host з локальним CA key:
# openssl x509 -req -in server.csr -CA ugv-ca.crt -CAkey <LOCAL_CA_KEY> ...
```

## Довіра на планшеті Sigma

- Канонічний CA: `/home/ugvs2/ugv-ca.crt` (SHA256 `3c400dc67daac1d25f584ea68e4816e9d188bb79be1a153e9ea9071374f36934`).
- Якщо новий серверний сертифікат підписаний **тим самим** CA — планшет **не** потребує нового CA-профілю.
- Bookmark після fix: `https://192.168.110.60/` (не `.59`).

КІНЕЦЬ ЗВІТУ CURSOR
