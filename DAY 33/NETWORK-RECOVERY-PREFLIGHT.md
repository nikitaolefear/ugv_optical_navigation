# DAY 33 · Network recovery preflight

03.12.2026, близько 11:55 UTC. `wlan0` UP, 192.168.110.60/24. DHCP через NetworkManager, ipv4.method=auto. dhcpcd і systemd-networkd inactive. Сервер DHCP 192.168.110.1, lease 7200 с, expiry 13:22:36 UTC. MAC активного інтерфейсу збігся з даними раніше підготовленої процедури Ruijie. Ознак нового USB over-current у доступному журналі поточного boot під час знімка не виявлено.

| Компонент | Стан |
|---|---|
| nginx | failed. Журнал підтверджує bind 192.168.110.59:443, EADDRNOTAVAIL. Порт 443 відсутній. |
| Auth | active, Gunicorn 127.0.0.1:8083. Ефективний `UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.59`. |
| Gateway | active, локальний ingress Unix socket, без TCP listener. |
| Owner | active, локальний backend Unix socket і 127.0.0.1:8084. |
| SSH | active, :22 IPv4/IPv6. [Причина відмови BatchMode](SSH-RECOVERY.md). |

Auth має `After=gateway`, gateway має `After=Owner`. Це порядок старту. У прочитаних Requires/BindsTo/PartOf/PropagatesStopTo відсутній зв'язок, який вимагав би рестарту Owner через nginx/auth. Пакет `47160a88bf51e7c081a10396cd1f6af03c0cf3a5` збігається з наявним package tree, 17/17 сум звірено. 19/19 offline tests — попередній результат. Bind unit, renderer та NM dispatcher охоплюють nginx/auth. Мережевий шлях можна відновити без зміни Owner або Stage B після закриття TLS, reservation і read-only web policy.

Мінімальний майбутній перелік змін наведено у [штатному install/rollback](../DAY%2031/patches/hmi-nginx-bind/INSTALL-ROLLBACK.md): renderer, NM helper та dispatcher, bind unit і його enable-state, nginx/auth drop-ins, generated nginx conf та origin env. За потреби окремо замінити leaf/key після TLS допуску. Перед будь-яким записом зафіксувати хеші, власників, режими та початкову відсутність файлів і PID Owner. У відкаті спочатку зупинити зовнішній nginx і вимкнути новий dispatcher, відновити попередні версії або відсутність файлів та enable-state, повернути початковий origin і TLS пару. Виконати daemon-reload і відновити auth. Якщо конфіг повернувся на недоступну .59, залишити nginx зупиненим. Owner і gateway не перезапускати.

## Ruijie

Reservation **UNKNOWN**. Поточний lease підтверджує лише видану адресу. На Pi звірити MAC командою `cat /sys/class/net/wlan0/address`. Оператор у LAN/DHCP Ruijie перевіряє Static IP / DHCP Reservation для цієї MAC → 192.168.110.60, відсутність дубля адреси та відповідність клієнту wlan0. Якщо запис відсутній, додати тільки після окремого дозволу на роутер. Після застосування дочекатися штатного renew, звірити `ip -4 -o addr show wlan0` і `nmcli -f IP4,DHCP4 device show wlan0`. Не виконувати reconnect заради перевірки. [Інструкція Ruijie](../DAY%2031/patches/hmi-nginx-bind/DHCP-RUIJIE.md)
