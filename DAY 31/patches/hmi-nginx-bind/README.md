# CURSOR | DAY 31

# HMI nginx bind — стійкість до зміни DHCP IP

## Проблема

Живий `/etc/nginx/conf.d/ugv-hmi.conf` і `UGV_HMI_PUBLIC_ORIGIN` жорстко вказують на `192.168.110.59`. Після DHCP wlan0 = `192.168.110.60` nginx не стартує (`bind() ... Cannot assign requested address`), HTTPS ззовні відсутній. Auth на `127.0.0.1:8083` живий, але без nginx недоступний планшету.

## Варіанти

| Варіант | Висновок |
|---|---|
| Механічно `.59` → `.60` | Тимчасово; знову зламається на наступному DHCP |
| `listen 443` на всіх інтерфейсах | Відхилено: відкриє wg0/`10.0.0.3` і будь-який майбутній iface |
| Лише hostname `raspberrypi.local` | mDNS на планшетах ненадійний; `TRUSTED_HOSTS` = один hostname з PUBLIC_ORIGIN |
| DHCP reservation + wlan0-only renderer | **Обрано**: стабільна адреса + автоматичне оновлення listen/origin у межах `192.168.110.0/24` |

## Мережеві обмеження після виправлення

- HTTPS лише на поточній IPv4 **wlan0** у `192.168.110.0/24`.
- Немає listener на `0.0.0.0`, `::`, `wg0`, `eth0`.
- Gunicorn лишається `127.0.0.1:8083` (немає прямого зовнішнього доступу до auth/Owner API в обхід nginx).
- Owner loopback `:8084` не відкривається назовні.
- WireGuard `10.0.0.3` не отримує HMI listener (чинна політика LAN-only HMI).
- RBAC / CSRF / Secure cookies / `TRUST_PROXY` зберігаються; PUBLIC_ORIGIN синхронізується з listen IP.

## Запуск після reboot

Сам файл `render_ugv_hmi_bind.py` **не** гарантує відновлення. Інтеграція:

- `ugv-hmi-nginx-bind.service` (oneshot, `After=network-online`)
- `nginx.service.d/ugv-hmi-bind.conf` → `Requires=` + `After=` bind
- `ugv-hmi-auth.service.d/auth-after-bind.conf` → те саме + `zz-public-origin.conf`
- **NetworkManager** dispatcher `/etc/NetworkManager/dispatcher.d/99-ugv-hmi-bind` (фактичний DHCP-клієнт на Pi: NM active, dhcpcd відсутній)
- Опційний dhcpcd hook лише якщо dhcpcd повернуть

При повторній зміні DHCP: NM-dispatcher перерендерює listen/origin; якщо TLS SAN не покриває нову IP — fail closed. Reboot-шлях тримають systemd `Requires=` на nginx/auth (не залежить від DHCP-клієнта).

## Файли пакета

- `render_ugv_hmi_bind.py` — рендер conf + origin env + перевірка TLS SAN
- `ugv-hmi-nginx-bind.service` — oneshot перед nginx/auth
- `nginx-ugv-hmi-bind.conf` / `auth-after-bind.conf` — lifecycle Requires
- `zz-public-origin.conf` — auth читає `/etc/ugv-hmi/public-origin.env`
- `ugv-hmi-bind-nm-dispatcher.sh` — основний хук (NetworkManager)
- `ugv-hmi-bind-dhcpcd.sh` — запасний хук, якщо dhcpcd знову увімкнуть
- `TLS-STATUS.md`, `DHCP-RUIJIE.md`
- `test_render_ugv_hmi_bind.py` — офлайн, включно з повторною зміною DHCP IP
- `INSTALL-ROLLBACK.md` — порядок Codex

КІНЕЦЬ ЗВІТУ CURSOR
