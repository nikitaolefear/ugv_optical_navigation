# CURSOR | DAY 33 — HTTPS HMI restore на 192.168.110.60

**Гілка:** `feature/ugv-day33-https-restore`  
**Renderer джерело:** `7feceea283d9a4154cce49197c86ce1c39fe8612` (`DAY 33/NGINX-OFFLINE-ACCEPTANCE.md` → **59/59**)  
**Обсяг:** лише nginx conf + auth PUBLIC_ORIGIN; **без** NetworkManager / Owner / Stage B / serial.

## Базовий стан

| Параметр | До |
|---|---|
| nginx | failed (`listen 192.168.110.59:443`) |
| ugv-hmi-auth | active, `UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.59` |
| Owner `ugv-hmi` PID | **956** |
| Live leaf FP | `85:0B:9A:89:75:1F:D9:49:E7:FB:FA:AA:19:73:66:42:3E:EC:73:9E:B5:08:0F:24:50:36:A9:C2:29:ED:F5:12` (**MATCH**) |
| SAN | `IP Address:192.168.110.60` |

**Резервна копія:** `/var/backups/ugv-day33-https-20261203/`  
(`ugv-hmi.conf`, `ugv-hmi-auth.service`, `ugv-hmi-auth.service.d/`, `*.before`)

## Зміни (nginx/auth only)

1. `/etc/nginx/conf.d/ugv-hmi.conf` — renderer 7feceea, `listen 192.168.110.60:443`, allowlist + `location / { return 404; }`.
2. `/etc/ugv-hmi/public-origin.env` → `UGV_HMI_PUBLIC_ORIGIN=https://192.168.110.60`.
3. Drop-in `ugv-hmi-auth.service.d/zz-public-origin.conf` — `Environment=…60` (+ EnvironmentFile).  
   Перший варіант з `UnsetEnvironment` лишав змінну порожньою (main-unit `Environment=.59` + Unset → порожньо → `/login` 400); виправлено явним `Environment=.60`.
4. `nginx -t` OK → `systemctl restart ugv-hmi-auth` → `systemctl start nginx`.
5. NM dispatcher / bind unit / Stage B — **не** встановлювались.

## Перевірки з Windows

| Перевірка | Результат |
|---|---|
| GET `https://192.168.110.60/login` з `C:\Users\user\UGV_TLS_v2\ugv-ca-v2.crt` (без `-k`) | **HTTP 200** |
| Peer cert SHA-256 FP на :443 | **MATCH** `85:0B:…:F5:12` |
| Listen | `192.168.110.60:443` only |
| Effective PUBLIC_ORIGIN (auth `/proc/environ`) | `https://192.168.110.60` |
| Owner PID | **956** (без змін) |
| GET `/unknown-day33-probe` | **404**; auth journal **UPSTREAM_CLEAN** |
| Control-matrix на живому upstream | **не** ганялась (залишена на dummy / 59/59 offline) |
| Sigma | **UNKNOWN** (планшет не перевірявся в цій сесії) |

## Відкат (за потреби)

```sh
BK=/var/backups/ugv-day33-https-20261203
sudo cp -a -- "$BK/ugv-hmi.conf" /etc/nginx/conf.d/ugv-hmi.conf
sudo cp -a -- "$BK/ugv-hmi-auth.service.d/." /etc/systemd/system/ugv-hmi-auth.service.d/ 2>/dev/null || true
sudo rm -f /etc/systemd/system/ugv-hmi-auth.service.d/zz-public-origin.conf
sudo rm -f /etc/ugv-hmi/public-origin.env
sudo systemctl daemon-reload
sudo systemctl restart ugv-hmi-auth.service
sudo nginx -t && sudo systemctl restart nginx.service || sudo systemctl stop nginx.service
```

КІНЕЦЬ
