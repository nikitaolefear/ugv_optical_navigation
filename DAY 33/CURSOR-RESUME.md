# CURSOR | DAY 33 — RESUME

| Поле | Значення |
|---|---|
| WD | `C:\Users\user\UGV-Day30\wt` |
| Гілка | `feature/ugv-day33-network-acceptance` |
| Tip (до WEB commit) | `804afa2` |
| SSH | PASS (`P2js…FrM`) |
| HTTPS / WEB | FAIL |
| nginx install | BLOCKED (SAN `.60` + DHCP confirm + допуск) |
| Read-only HMI live | BLOCKED |
| Secure | `C:\Users\user\Documents\UGV-Day33-secure-20261203` |

## Дії оператора (далі)

1. DHCP reservation confirm Ruijie MAC→`.60`.  
2. TLS leaf reissue SAN `IP:192.168.110.60` тим самим UGV Local CA.  
3. Допуск Codex на nginx/NM `47160a8` (без Stage B / Owner restart з Cursor).  
4. Імпорт/перевірка UGV Local CA на Sigma (не insecure).  
5. Live read-only за `SIGMA-FINAL-ACCEPTANCE.md` + WEB-READONLY card.

КІНЕЦЬ RESUME
