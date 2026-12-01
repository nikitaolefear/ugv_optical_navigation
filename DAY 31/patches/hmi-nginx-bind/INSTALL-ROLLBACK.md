# CURSOR | DAY 31

# Встановлення / відкат HMI nginx bind (wlan0)

Виконує **лише Codex** у погоджене вікно. Цей документ — підготовка. Живу конфігурацію з Cursor не змінювати.

## Обране рішення

1. **DHCP reservation** на роутері: MAC `wlan0` → стабільна адреса в `192.168.110.0/24` (рекомендовано залишити/зафіксувати поточну `.60`).  
2. **Рендерер bind**: `render_ugv_hmi_bind.py` пише `listen <wlan0-ipv4>:443` і `UGV_HMI_PUBLIC_ORIGIN=https://<wlan0-ipv4>`.  
3. **Не** слухати `0.0.0.0`, `::`, `wg0`/`10.0.0.3`, `eth0`. Auth лишається `127.0.0.1:8083`.  
4. **TLS**: сертифікат мусить містити IP SAN для поточної wlan0-адреси (і бажано майбутньої reserved). Hostname `raspberrypi.local` — лише додатковий SAN; канонічний origin для планшета = `https://<reserved-ip>/` (через `TRUSTED_HOSTS` з одного hostname).

## Перед встановленням

1. Backup:
   - `/etc/nginx/conf.d/ugv-hmi.conf`
   - `/etc/systemd/system/ugv-hmi-auth.service` (або лише факт, що drop-in новий)
   - вивід `openssl x509 -in /etc/ugv-hmi/tls/server.crt -noout -ext subjectAltName`
2. Якщо SAN не покриває поточну wlan0 IP — **спочатку** видати новий сертифікат від чинного UGV CA з IP SAN, встановити в `/etc/ugv-hmi/tls/`, довірити CA на планшеті. Без цього рендерер завершиться з помилкою (fail closed).
3. На роутері зарезервувати DHCP для wlan0.

## Порядок встановлення

```sh
set -e
pkg='DAY 31/patches/hmi-nginx-bind'
backup=$(sudo mktemp -d /var/backups/ugv-hmi-nginx-bind.XXXXXX)
sudo cp -a -- /etc/nginx/conf.d/ugv-hmi.conf "$backup/"
sudo sha256sum -c "$pkg/SHA256SUMS"
sudo install -D -o root -g root -m 0755 "$pkg/render_ugv_hmi_bind.py" /usr/local/libexec/ugv/render_ugv_hmi_bind.py
sudo install -D -o root -g root -m 0644 "$pkg/ugv-hmi-nginx-bind.service" /etc/systemd/system/ugv-hmi-nginx-bind.service
sudo install -D -o root -g root -m 0644 "$pkg/zz-public-origin.conf" /etc/systemd/system/ugv-hmi-auth.service.d/zz-public-origin.conf
sudo install -D -o root -g root -m 0644 "$pkg/ugv-hmi-bind-dhcpcd.sh" /usr/lib/dhcpcd/dhcpcd-hooks/99-ugv-hmi-bind
sudo mkdir -p /etc/ugv-hmi
sudo /usr/local/libexec/ugv/render_ugv_hmi_bind.py
sudo systemctl daemon-reload
sudo systemctl enable ugv-hmi-nginx-bind.service
sudo systemctl start ugv-hmi-nginx-bind.service
sudo systemctl restart nginx.service
sudo systemctl restart ugv-hmi-auth.service
```

Перевірка одразу після:

- `systemctl is-active nginx.service ugv-hmi-auth.service`
- `ss -lntn | grep ':443'` → лише поточна wlan0 IP, не `0.0.0.0`, не `10.0.0.3`
- `curl --cacert <ugv-ca> -sS -o /dev/null -w '%{http_code}\n' https://<wlan0-ip>/login` → 200
- Без логіну команди гальм не надсилати. Після логіну — лише status readback.

## Відкат

```sh
sudo systemctl disable ugv-hmi-nginx-bind.service || true
sudo rm -f /etc/systemd/system/ugv-hmi-nginx-bind.service
sudo rm -f /etc/systemd/system/ugv-hmi-auth.service.d/zz-public-origin.conf
sudo rm -f /usr/lib/dhcpcd/dhcpcd-hooks/99-ugv-hmi-bind
sudo rm -f /usr/local/libexec/ugv/render_ugv_hmi_bind.py
sudo cp -a -- "$backup/ugv-hmi.conf" /etc/nginx/conf.d/ugv-hmi.conf
sudo systemctl daemon-reload
sudo systemctl restart ugv-hmi-auth.service
# nginx стартує лише якщо backup-адреса знову існує на wlan0
sudo nginx -t && sudo systemctl restart nginx.service || sudo systemctl stop nginx.service
```

Якщо backup знову містить `.59`, а на інтерфейсі `.60`, nginx знову не підніметься — це очікувано; тримати HMI недоступним до нової адреси або нового пакета.

КІНЕЦЬ ЗВІТУ CURSOR
