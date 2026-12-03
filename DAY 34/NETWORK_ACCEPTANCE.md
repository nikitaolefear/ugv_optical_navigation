# DAY 34 — Network acceptance audit (passive)

**No changes** to nginx, TLS, DHCP, SSH, NM, Owner.

## Reachability

| Check | Result | Evidence |
|---|---|---|
| wlan0 IPv4 lease `192.168.110.60` | **PASS** | `ip -4 -o addr show wlan0` |
| MAC `2C:CF:67:AD:5D:F2` | **PASS** | sysfs + Windows ARP `2C-CF-67-AD-5D-F2` |
| DHCP **reservation** (Ruijie Static IP) | **UNKNOWN** | lease confirmed; no Ruijie UI confirmation this session → «оренда підтверджена, reservation UNKNOWN» |
| SSH BatchMode from Windows | **PASS** | `ugvs2@raspberrypi` |
| WEB HMI HTTPS listen | **PASS** | `192.168.110.60:443` ; nginx/auth/Owner active |
| GET `/login` with `UGV_TLS_v2\ugv-ca-v2.crt` (no `-k`) | **PASS** HTTP 200 |
| HTTPS leaf SAN | **PASS** | SAN `IP Address:192.168.110.60`; peer FP `85:0B:9A:89:…:F5:12` |
| Local leaf file match | **PASS** | `UGV_TLS_v2\hmi-192.168.110.60.crt` same FP |
| Read-only endpoints | **PASS** | `/api/status`→401, `/api/session`→401 (auth required); `/unknown-day34`→404 (allowlist) |
| Offline / LAN without internet dependency | **PASS** | login by IP succeeds; WAN DNS currently resolves but not required for HMI |

## CA materials (public facts only)

| Item | Result |
|---|---|
| CA present under `C:\Users\user\UGV_TLS` | **PASS** — `ugv-ca.crt` (v1 Local CA) |
| CA present under `C:\Users\user\UGV_TLS_v2` | **PASS** — `ugv-ca-v2.crt` (HMI Root CA v2); used for live HTTPS |
| Windows trust store (Root/CA) for CA v2 | **FAIL / NOT PRESENT** — checks used explicit cacert file |
| `CA_KEY_MATCH` v1 (`ugv-ca.key`) | **UNKNOWN** — private key encrypted; password not used |
| `CA_KEY_MATCH` v2 (`ugv-ca-v2.key`) | **UNKNOWN** — private key encrypted; password not used |
| Private keys | **not** printed, copied, or committed |

## Services observed (read-only)

nginx **active**, `ugv-hmi-auth` **active**, `ugv-hmi` **active**; listen only `192.168.110.60:443`.
