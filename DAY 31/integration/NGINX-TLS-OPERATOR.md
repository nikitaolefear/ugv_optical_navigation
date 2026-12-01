# CURSOR | DAY 31

# TLS / nginx — офлайн процедура (пакет `47160a8`)

**Install BLOCKED** до окремого допуску. Owner не чіпати. CA private key **лише** на signing host — не в чат/Git/журнали/Pi «для зручності».

## 0. Передумови

- DHCP reservation: MAC `2C:CF:67:AD:5D:F2` → `192.168.110.60` (`patches/hmi-nginx-bind/DHCP-RUIJIE.md`).
- Пакет: SHA `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`.
- Етап А / HOLD стабільність — за окремим треком; nginx down ≠ fail Owner.

## 1. Перевірка живого TLS (Codex, після sudo)

```sh
sudo openssl x509 -in /etc/ugv-hmi/tls/server.crt -noout -subject -issuer -dates -ext subjectAltName
sudo openssl x509 -in /etc/ugv-hmi/tls/server.crt -noout -fingerprint -sha256
```

Очікування зараз: SAN лише `.59` → потрібен reissue на `.60`.

## 2. CSR (на Pi або ізольованому host)

```sh
openssl req -new -newkey rsa:2048 -nodes \
  -keyout server.key -out server.csr \
  -subj '/CN=192.168.110.60' \
  -addext 'subjectAltName=IP:192.168.110.60,DNS:raspberrypi.local'
```

Передати на signing host **лише CSR** (не CA key).

## 3. Підпис тим самим UGV Local CA

На signing host (локальний CA key):

```sh
openssl x509 -req -in server.csr -CA ugv-ca.crt -CAkey <LOCAL_CA_KEY> \
  -CAcreateserial -out server.crt -days 365 \
  -copy_extensions copy
openssl verify -CAfile ugv-ca.crt server.crt
openssl x509 -in server.crt -noout -ext subjectAltName   # має містити 192.168.110.60
```

## 4. Встановлення nginx/NM без втручання в Owner

За `patches/hmi-nginx-bind/INSTALL-ROLLBACK.md`:

- backup живих conf/origin/tls
- install renderer + `nm_bind_event.py` + NM dispatcher + systemd Requires
- **не** restart Owner; nginx/auth лише за процедурою пакета
- перевірити `listen 192.168.110.60:443` і відсутність `0.0.0.0` / wg0

## 5. Rollback

Процедура в тому ж `INSTALL-ROLLBACK.md` (повернути conf/origin/tls, прибрати NM dispatcher / units).

КІНЕЦЬ ЗВІТУ CURSOR
