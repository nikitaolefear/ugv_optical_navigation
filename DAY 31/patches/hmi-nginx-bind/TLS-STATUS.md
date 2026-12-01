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
| SHA256 fingerprint | `E0:A9:F2:B1:3E:26:93:BE:AE:7F:C2:E3:F0:0F:6D:78:E0:08:FE:F8:5A:D6:38:4B:9F:70:34:58:70:4F:9D:02` |
| SHA256 файлу | `ac46865e848efc1319c1a992a4fd2a4cb071232e1ae525a3fc97943fd6522d4a` |

## Чи потрібне перевипускання

**Так.** Рендерер bind fail-closed без IP SAN для поточної wlan0 (`192.168.110.60`). Строк дії ще валідний (~1 рік), але SAN не покриває нову адресу.

## Безпечна процедура перевипуску (без вимкнення TLS-перевірок)

Виконує Codex/оператор з доступом до **приватного ключа UGV Local CA** (не в GitHub, не в цьому пакеті).

1. На Pi (або на CA-хості) створити новий ключ сервера і CSR з SAN:
   - `IP:192.168.110.60`
   - опційно `DNS:raspberrypi.local` (лише якщо планшет реально ходитиме по hostname; канонічний PUBLIC_ORIGIN лишається `https://192.168.110.60`)
2. Підписати CSR чинним UGV Local CA (той самий, чий `ugv-ca.crt` уже на планшеті).
3. Встановити лише `server.crt` + `server.key` у `/etc/ugv-hmi/tls/` з попереднім backup. Права: key `0600` root, crt читається nginx.
4. `openssl verify -CAfile /path/to/ugv-ca.crt /etc/ugv-hmi/tls/server.crt`
5. Перевірити SAN: `openssl x509 -in ... -noout -ext subjectAltName` містить `192.168.110.60`.
6. Не ставити `ssl_verify_client off` «для зручності», не вчити планшет ігнорувати TLS, не використовувати `--insecure` у штатних перевірках.

Приклад генерації (ключі лишаються поза репозиторієм):

```sh
openssl req -new -newkey rsa:2048 -nodes \
  -keyout server.key -out server.csr \
  -subj '/CN=192.168.110.60' \
  -addext 'subjectAltName=IP:192.168.110.60,DNS:raspberrypi.local'
# далі: openssl ca / x509 -req -CA ugv-ca.crt -CAkey <CA_PRIVATE_KEY> ...
```

## Довіра на планшеті Sigma

- Канонічний CA: `/home/ugvs2/ugv-ca.crt` (SHA256 `3c400dc67daac1d25f584ea68e4816e9d188bb79be1a153e9ea9071374f36934`).
- Якщо новий серверний сертифікат підписаний **тим самим** CA — планшет **не** потребує нового CA-профілю; достатньо вже встановленої довіри до UGV Local CA.
- Якщо CA змінюється — тоді імпортувати новий CA в систему/браузер планшета (Settings → Security / Trusted credentials) **до** переходу на новий origin.
- Bookmark після fix: `https://192.168.110.60/` (не `.59`).

КІНЕЦЬ ЗВІТУ CURSOR
