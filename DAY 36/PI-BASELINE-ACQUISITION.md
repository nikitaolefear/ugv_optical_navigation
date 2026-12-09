# ЗВІТ CURSOR | DAY 36 — PI BASELINE ACQUISITION

**When:** 2026-12-07, read-only SSH after operator admission for this acquisition.  
**Host:** `ugvs2@192.168.110.60`  
**Windows copy:** `C:\Users\user\Documents\UGV-Day36-secure-20261207\pi-baseline\`  
**Installer pin:** `bundle.py` `TARGETS` and `DEPENDENCIES` in the accepted Stage B source.  
**stage / install:** not run.

## Result

`bundle.py stage` digest gate: **PASS** on the live files.

Twelve files that must exist match the pinned SHA256. Three files that must be absent are absent. None of the paths is a symlink. `ugvs2` could read every path, including the recovery drop-in. sudo was not required.

Local copies match the Pi hashes byte for byte. The Windows tree uses the bundle key (`owner/...`, `frontend/...`, `recovery/...`). The live path is `ROOTS[site] / rest`, with `owner` → `/var/lib/ugv-day30-4e59f5a/payload` and `frontend` → `/opt/ugv-disarm/package`.

## Files stage checks

| Bundle key | Live result | SHA256 |
|---|---|---|
| `owner/owner/web_hmi/pixhawk_telemetry.py` | present, 22240 B | `59c34de14bf7fcc705ee1f2e5ad37734faefe56610bf8bfb503533e380d6b6a9` |
| `owner/owner/stop_latch_test/hold_runner.py` | present, 52713 B | `554a77f44eb28eea20862460b8e9354bdc33c55573f6de9117f59b35f3f1f3b3` |
| `owner/production_stop/owner_bridge.py` | present, 14339 B | `f62201088ef44847fe7afc78e53ef563538bc7993b24711f191192247504aef8` |
| `owner/disarm_control/ipc.py` | present, 13214 B | `f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9` |
| `frontend/auth/web_hmi/telemetry_bridge.py` | present, 7097 B | `28f60e8a1b1aef48a36451b048f0e5c0b73d5f00a391afd1b14e447862d8d785` |
| `frontend/auth/web_hmi/static/brakes.js` | present, 13887 B | `656aa2cbc5e84bb9cabb2a13031625c30757fa81b0455248be70cecacbb0da83` |
| `frontend/auth/web_hmi/templates/index.html` | present, 5184 B | `d024e30a6d986e41dc0184e1be9f526a9e5f85383654e39905f3fb202c53c4d3` |
| `frontend/auth/web_hmi/app.py` | present, 31701 B | `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b` |
| `frontend/disarm_control/gateway.py` | present, 9451 B | `acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc` |
| `frontend/disarm_control/ipc.py` | present, 10072 B | `3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25` |
| `owner/production_stop/brake_link.py` | present, 10814 B | `19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae` |
| `owner/production_stop/bench_brake_link.py` | present, 9519 B | `1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af` |
| `owner/owner/web_hmi/fc_boot_guard.py` | **absent** | pin is absent |
| `owner/production_stop/control_authority.py` | **absent** | pin is absent |
| `owner/production_stop/web_manual_link.py` | **absent** | pin is absent |

## Recovery files

These are not inputs to `stage`. `install` and `rollback` require them to match the package copies. Both match.

| Live path | SHA256 |
|---|---|
| `/usr/local/libexec/ugv/start_hold_only.py` | `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7` |
| `/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf` | `64aa4a5f9ea5100313f4663b2b201725541000a080767432604a29f35e40b4af` |

## Not done

No `stage`, no `install`, no service restart, no Pixhawk or parameter change, no file written on the Pi. POWER1, hardware acceptance, and the previous 35-minute HOLD FAIL are unchanged. This pass is the digest gate only.

КІНЕЦЬ ЗВІТУ CURSOR
