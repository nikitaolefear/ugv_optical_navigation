CODEX | DAY 31

## Nginx — BLOCKED для встановлення

Пакет Cursor `c8e7c0d072e9299cf1ef64a22a1090cb7d78977b` збережено
в `DAY 31/patches/hmi-nginx-bind` без змін. У тимчасовій копії
пройшли 12 перевірок SHA256 та 8 тестів рендерера, SAN, зміни адреси й
systemd-залежностей. Інтегрований HMI використовує той самий Gunicorn
loopback і читає `UGV_HMI_PUBLIC_ORIGIN` для trusted host. Рендерер
зберігає проксі до 127.0.0.1:8083 та обмежує HTTPS IPv4 wlan0.
Це офлайн-звірка сумісності першого запуску. Реальна DHCP-подія
в цьому середовищі не перевірялася.

Read-only знімок 1 грудня 2026, 11:53–11:54 UTC. На wlan0
192.168.110.60/24, NetworkManager active і керує DHCP із 192.168.110.1.
dhcpcd і systemd-networkd inactive. NetworkManager-wait-online
enabled. Штатний hook пакета для dhcpcd **не виконається** на поточному
клієнті. Поточна оренда сама по собі не підтверджує reservation.
Живий публічний сертифікат root-only. Читання SAN/SHA через sudo -n
потребує пароля. Свідок Cursor містить лише IP SAN .59.

## Після повернення оператора

1. Окремо погодити nginx. Підтвердити reservation wlan0 → .60 у
   відповідального за роутер і прочитати живий SAN/SHA погодженим
   привілейованим шляхом. Якщо .60 відсутня в SAN, підготувати
   погоджений сертифікат із .60 і чинним довіреним CA.
2. Узгодити з Cursor адаптацію подій під NetworkManager або публічно
   прийняти режим із підтвердженою резервацією та ручною процедурою
   після зміни адреси. Поточний dhcpcd hook не встановлювати як
   механізм оновлення DHCP на цій Pi.
3. Після закриття блокерів звірити SHA пакета, резервувати чинний
   nginx conf, auth drop-in, bind unit, origin env і TLS-матеріали, яких
   торкнеться погоджене встановлення. Застосувати [процедуру Cursor](../patches/hmi-nginx-bind/INSTALL-ROLLBACK.md)
   з погодженим варіантом DHCP. Перевірити Requires/After, nginx -t,
   єдиний HTTPS listener wlan0 і TLS login з довіреним CA.
4. При відмові повернути погоджені резервні копії та конфігурацію units.
   Якщо старий конфіг вимагає недоступну .59, лишити nginx зупиненим.
   Жодна мережна дія не потребує serial або запуску керування ровером.

КІНЕЦЬ ЗВІТУ CODEX.

## Фінальний пакет NetworkManager · після приймання А

Відновлено точні файли пакета `47160a88bf51e7c081a10396cd1f6af03c0cf3a5`
з гілки Cursor на `1c0687ce14d03cf6e961dd30fb9d6413e36f6922`.
У підготовчому checkout всі 17 SHA та 19 офлайн-тестів пройшли. Dispatcher
NetworkManager замінює dhcpcd для цієї Pi. Його шлях, bind unit і
залежності стосуються nginx та ugv-hmi-auth. Owner `ugv-hmi.service`
у переліку запусків/рестартів відсутній. У погоджене вікно зафіксувати
PID Owner до і після, зберегти його стабільним.

**BLOCKED.** DHCP reservation .60 не підтверджена. Read-only OpenSSL
живого сертифіката через sudo -n зупинився на автентифікації.
Публічний свідок Cursor містить лише SAN .59. Доступ до захищеного
середовища UGV Local CA не підтверджено. Жодних ключів не відкривали,
не копіювали, не створювали.

Порядок після допуску:

1. Оператор підтверджує reservation .60, доступ до захищеного підписанта
   чинного UGV Local CA та дає окремий дозвіл на TLS/nginx.
2. Codex читає SAN, fingerprint та SHA живого **публічного** сертифіката.
   Якщо .60 відсутня, у погодженому середовищі готується серверний ключ
   та CSR з SAN IP 192.168.110.60. Підписанту передається CSR, а назад
   повертається лише підписаний сертифікат. Ключ CA не залишає середовища.
   Перевірити довіру чинним публічним CA, SAN і відповідність пари ключа/
   сертифіката. Приватний матеріал не включати у відкриті маніфести.
3. Звірити SHA пакета. Зберегти одну захищену rollback-копію всіх
   цільових файлів і зафіксувати відсутні, а також стан enable bind unit.
   Окремо включити сертифікат/ключ, origin env, nginx conf та обидва
   системні drop-in, renderer, dispatcher і bind unit. Зберегти режими
   та власників. Ключі лишаються в погодженому захищеному сховищі.
4. Виконати [порядок Cursor](../patches/hmi-nginx-bind/INSTALL-ROLLBACK.md)
   із NM dispatcher. Увімкнути bind unit, перевірити nginx -t, застосувати
   лише bind/nginx/auth. Перевірити HTTPS .60 з довіреним CA, listener
   лише wlan0 і read-only HMI. Перевірити незмінний PID Owner.
5. За FAIL вимкнути новий dispatcher/bind, повернути файли чи їх
   початкову відсутність та стан enable, daemon-reload. Запустити nginx
   лише за валідного backup-конфігу і наявної адреси. Owner не чіпати.

КІНЕЦЬ ЗВІТУ CODEX.

## Підготовка операції TLS · без live-змін

1. Після окремого допуску й штатного sudo прочитати **публічний** живий
   сертифікат: `openssl x509 -in /etc/ugv-hmi/tls/server.crt -noout
   -ext subjectAltName -issuer -dates -fingerprint -sha256`. Звірити
   з чинним публічним UGV Local CA, перевірити IP і DHCP reservation .60.
2. Якщо потрібен новий leaf, у погодженій захищеній теці поза
   Git, із обмеженими правами, створити ключ сервера та CSR. Передати
   підписанту лише CSR. Чинний CA підписує в захищеному середовищі з
   явно заданим IP SAN .60 і повертає підписаний сертифікат. CA private
   key лишається у підписанта.

   ```sh
   umask 077
   openssl req -new -newkey rsa:2048 -noenc -keyout server.key -out server.csr \
     -subj '/CN=192.168.110.60' -addext 'subjectAltName=IP:192.168.110.60'
   openssl req -in server.csr -noout -verify
   openssl verify -purpose sslserver -verify_ip 192.168.110.60 -CAfile ugv-ca.crt server.crt
   openssl x509 -in server.crt -noout -checkip 192.168.110.60
   ```

   Додатково звірити строк дії, fingerprint і SHA256 лише публічних
   ключів із leaf та серверного ключа (`openssl pkey -pubout` в
   конвеєрі до SHA256). Пакет і Git не містять приватних ключів.
3. У погоджене вікно зберегти одну rollback-копію цільових файлів,
   прав і стану unit. Звірити SHA пакетів. Поставити leaf і ключ із
   обмеженими правами, потім renderer і NM dispatcher за інструкцією
   Cursor `47160a8`. Перевірити HTTPS лише на wlan0, CA-довіру
   планшета, nginx -t і незмінний PID Owner. При невідповідності
   повернути TLS/origin/nginx/dispatcher і стан unit з backup,
   відновити лише валідний listener. Owner не перезапускати.

CSR, TLS і nginx не змінювались. Підписант, живий SAN і reservation
залишаються непідтвердженими до окремого допуску.

КІНЕЦЬ ЗВІТУ CODEX.
