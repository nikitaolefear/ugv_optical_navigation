# DAY 33 · TLS preflight та відновлення

Активна конфігурація nginx вказує `/etc/ugv-hmi/tls/server.crt`. При nginx failed фактичний сертифікат не видається на :443. Файл захищено, `sudo -n` вимагає пароль. Живі Subject, Issuer, SAN, validity, fingerprint і chain мають статус **UNKNOWN**.

Локальний публічний свідок `~/server.crt` збігся за SHA256 файлу з DAY 31. Subject .59, Issuer UGV Local CA, чинність 13.11.2026 12:18:51 UTC — 13.11.2027 12:18:51 UTC. SAN лише IP .59, chain до звіреної публічної `~/ugv-ca.crt` OK. Фактичний fingerprint свідка завершується `9F:70:34:58:70:4F:9D:02`. У тексті DAY 31 пропущені два байти `34:58`. `raspberrypi.local` на Pi резолвиться в .60. Для використання з клієнта потрібні DNS/mDNS на самому клієнті, DNS SAN, узгоджений nginx server_name та PUBLIC_ORIGIN. Базовий варіант використовує IP .60.

З консолі Pi зі штатною автентифікацією:

```sh
sudo openssl x509 -in /etc/ugv-hmi/tls/server.crt -noout -subject -issuer -dates -ext subjectAltName -sha256 -fingerprint
sudo sha256sum /etc/ugv-hmi/tls/server.crt
sudo openssl verify -CAfile /home/ugvs2/ugv-ca.crt -purpose sslserver \
  -verify_ip 192.168.110.60 /etc/ugv-hmi/tls/server.crt
```

Після перевірки reservation та окремого дозволу, лише якщо leaf не проходить перевірку .60, підготувати в захищеній теці поза Git новий серверний ключ і CSR:

```sh
umask 077
openssl req -new -newkey rsa:2048 -noenc -keyout server.key -out server.csr \
  -subj '/CN=192.168.110.60' -addext 'subjectAltName=IP:192.168.110.60'
openssl req -in server.csr -noout -verify
```

Штатний підписант — оператор на захищеному signing host чинного UGV Local CA. Конкретний host і доступ треба підтвердити. Передати лише CSR, погоджений SAN і призначення serverAuth. До встановлення перевірити chain і відповідність IP з `openssl verify`, порівняти SHA256 DER публічних ключів сертифіката і серверного ключа, звірити SAN та строк дії. Якщо погоджено DNS-імʼя, додати DNS SAN і окрему перевірку `-verify_hostname`. Приватний ключ CA лишається у підписанта. Відкат повертає попередню пару leaf/key і відповідну конфігурацію як одне ціле. За невідповідності SAN nginx лишається закритим. Підпис і встановлення не виконувалися.
