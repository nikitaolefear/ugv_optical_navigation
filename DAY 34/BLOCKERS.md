# DAY 34 — Blockers

1. **Windows full Stage B staged E2E BLOCKED** — `bundle.py stage` requires Pi baseline digests at `/var/lib/ugv-day30-4e59f5a/payload` and `/opt/ugv-disarm/package`; absent on this host.  
2. **Real installer/rollback sandbox BLOCKED** — depends on (1).  
3. **Live Stage B installation BLOCKED** — hardware USB / prior ABORT; also forbidden by DAY 34 scope.  
4. **DHCP reservation UNKNOWN** — lease `.60` + MAC OK; Ruijie Static IP not confirmed in UI this session.  
5. **CA_KEY_MATCH UNKNOWN** — CA private keys encrypted; no password used; keys not exported.  
6. **Windows OS trust store** — UGV CA v2 not imported; HTTPS checks rely on explicit `ugv-ca-v2.crt`.  
7. **Sigma tablet acceptance** — not run this session (**UNKNOWN**).  
8. **Physical trials** — deferred pending components (operator).
