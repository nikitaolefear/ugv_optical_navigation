# CURSOR | DAY 31

# Цільова перевірка залежностей від `192.168.110.59`

Історичні звіти й резервні копії **не змінювались**.

## Активні конфігурації на Pi (read-only, 2026-12-01)

| Місце | Залежність від `.59` | Дія пакета |
|---|---|---|
| `/etc/nginx/conf.d/ugv-hmi.conf` `listen`/`server_name` | Так — причина падіння nginx | Замінюється рендерером на поточну wlan0 IP |
| `/etc/systemd/system/ugv-hmi-auth.service` `UGV_HMI_PUBLIC_ORIGIN` | Так — `TRUSTED_HOSTS` | Перекривається drop-in + `/etc/ugv-hmi/public-origin.env` |
| `/etc/ugv-hmi/tls/server.crt` | Ймовірно SAN лише для `.59` (каталог `0700`, без sudo не прочитано) | Перед install обов’язкова перевірка/перевипуск SAN |
| Auth bind `127.0.0.1:8083` | Ні | Без змін |
| Gateway / Owner units | Ні (не знайдено `.59` у unit-файлах) | Без змін |
| WireGuard `10.0.0.3` | Ні як HMI listener | Без змін; новий пакет **не** слухає wg0 |
| `sites-enabled` | Порожньо; default не увімкнений | Без змін |

## Неактивні / історичні згадки (не чіпати)

- `~/ugv1-checkpoints/**`, `deploy_snapshot_20261116/**`, DAY 30 звіти/скрипти з URL `.59`
- Приклади `nginx-ugv-hmi.conf.example`, тести auth з хардкодом `.59`

## HTTPS-сертифікат і hostname

- Канонічний доступ планшета після fix: `https://<wlan0-ip>/` (зараз очікується `.60` після reservation).
- `raspberrypi.local` можна додати в SAN як додатковий DNS, але PUBLIC_ORIGIN лишається IP — інакше треба змінити bookmark і origin синхронно.
- Якщо сертифікат покриває лише `.59`, а wlan0 = `.60`, рендерер **BLOCKED** до нового сертифіката (fail closed).

КІНЕЦЬ ЗВІТУ CURSOR
