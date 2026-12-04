# CURSOR | DAY 31

# Встановлення / відкат HMI nginx bind (wlan0)

Виконує **лише Codex** у погоджене вікно. Живу конфігурацію з Cursor не змінювати.

## Передумови (блокери до старту)

1. DHCP reservation MAC `2C:CF:67:AD:5D:F2` → `192.168.110.60` (`DHCP-RUIJIE.md`).
2. TLS SAN містить `IP:192.168.110.60` (`TLS-STATUS.md`). Живий cert SHA звірити з свідком або новим випуском.
3. Backup чинних файлів.

## Обране рішення

DHCP reservation + wlan0-only renderer + **жорсткі systemd Requires** на nginx/auth.  
Не слухати `0.0.0.0` / `wg0`. Auth `127.0.0.1:8083`.

## Порядок встановлення

```sh
set -e
pkg='DAY 31/patches/hmi-nginx-bind'
backup=$(sudo mktemp -d /var/backups/ugv-hmi-nginx-bind.XXXXXX)
sudo cp -a -- /etc/nginx/conf.d/ugv-hmi.conf "$backup/"
sudo sha256sum /etc/ugv-hmi/tls/server.crt | tee "$backup/live-server.crt.sha256"
sudo openssl x509 -in /etc/ugv-hmi/tls/server.crt -noout -ext subjectAltName | tee "$backup/live-san.txt"
sudo sha256sum -c "$pkg/SHA256SUMS"
sudo install -D -o root -g root -m 0755 "$pkg/render_ugv_hmi_bind.py" /usr/local/libexec/ugv/render_ugv_hmi_bind.py
sudo install -D -o root -g root -m 0755 "$pkg/nm_bind_event.py" /usr/local/libexec/ugv/nm_bind_event.py
sudo install -D -o root -g root -m 0644 "$pkg/ugv-hmi-nginx-bind.service" /etc/systemd/system/ugv-hmi-nginx-bind.service
sudo install -D -o root -g root -m 0644 "$pkg/nginx-ugv-hmi-bind.conf" /etc/systemd/system/nginx.service.d/ugv-hmi-bind.conf
sudo install -D -o root -g root -m 0644 "$pkg/zz-public-origin.conf" /etc/systemd/system/ugv-hmi-auth.service.d/zz-public-origin.conf
sudo install -D -o root -g root -m 0644 "$pkg/auth-after-bind.conf" /etc/systemd/system/ugv-hmi-auth.service.d/auth-after-bind.conf
# Pi використовує NetworkManager (не dhcpcd). Основний хук — NM dispatcher + flock.
sudo install -D -o root -g root -m 0755 "$pkg/ugv-hmi-bind-nm-dispatcher.sh" /etc/NetworkManager/dispatcher.d/99-ugv-hmi-bind
# Опційно, лише якщо dhcpcd знову увімкнуть:
# sudo install -D -o root -g root -m 0644 "$pkg/ugv-hmi-bind-dhcpcd.sh" /lib/dhcpcd/dhcpcd-hooks/99-ugv-hmi-bind
sudo mkdir -p /etc/ugv-hmi
sudo /usr/local/libexec/ugv/render_ugv_hmi_bind.py
sudo systemctl daemon-reload
sudo systemctl enable ugv-hmi-nginx-bind.service
sudo systemctl restart ugv-hmi-nginx-bind.service
sudo systemctl restart nginx.service
sudo systemctl restart ugv-hmi-auth.service
```

### Перевірка reboot-ланцюга (без зайвого reboot, якщо вже ставили)

```sh
systemctl show nginx.service -p Requires -p After | grep ugv-hmi-nginx-bind
systemctl show ugv-hmi-auth.service -p Requires -p After | grep ugv-hmi-nginx-bind
ss -lntn | grep ':443'
```

Очікування: `:443` лише на `192.168.110.60`, не `0.0.0.0`, не `10.0.0.3`.

### Після повного reboot Pi

1. `ugv-hmi-nginx-bind` відпрацьовує після `network-online`.
2. Пише conf + `public-origin.env`.
3. `nginx` і `ugv-hmi-auth` стартують лише після успішного bind (`Requires=`).
4. При зміні DHCP wlan0 NM-dispatcher `99-ugv-hmi-bind` знову рендерить, reload nginx, try-restart auth.

Якщо SAN не покриває нову IP — bind падає, nginx/auth **не** піднімаються зі старою брехнею (fail closed).

## Відкат

```sh
sudo systemctl disable ugv-hmi-nginx-bind.service || true
sudo rm -f /etc/systemd/system/ugv-hmi-nginx-bind.service
sudo rm -f /etc/systemd/system/nginx.service.d/ugv-hmi-bind.conf
sudo rm -f /etc/systemd/system/ugv-hmi-auth.service.d/zz-public-origin.conf
sudo rm -f /etc/systemd/system/ugv-hmi-auth.service.d/auth-after-bind.conf
sudo rm -f /etc/NetworkManager/dispatcher.d/99-ugv-hmi-bind
sudo rm -f /lib/dhcpcd/dhcpcd-hooks/99-ugv-hmi-bind
sudo rm -f /usr/local/libexec/ugv/render_ugv_hmi_bind.py
sudo rm -f /usr/local/libexec/ugv/nm_bind_event.py
sudo rm -f /run/ugv-hmi-bind.lock
sudo cp -a -- "$backup/ugv-hmi.conf" /etc/nginx/conf.d/ugv-hmi.conf
sudo systemctl daemon-reload
sudo systemctl restart ugv-hmi-auth.service
sudo nginx -t && sudo systemctl restart nginx.service || sudo systemctl stop nginx.service
```

КІНЕЦЬ ЗВІТУ CURSOR
