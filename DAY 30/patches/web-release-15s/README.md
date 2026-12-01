# Isolated WEB RELEASE window 3 s → 15 s

**Scope:** only `web_direct` / `UGVB_SERVICE=2` / wire `UGVWEBBR01`.  
**Not changed:** lease 350 ms, STOP/APPLY priority, clamp on lost permit, no auto re-RELEASE, DISARMED/inhibit, CH8 3 s, motion modes, 10 s post-APPLY record.

| Layer | Change |
|---|---|
| Owner `BenchBrakeLink` | `release_s` → 15.0 iff `web_direct` (property); else 3.0 |
| Lua `ugv_brake.lua` | `web_window = 15000` (only when `web_started`, i.e. direct WEB) |
| HMI `brakes.js` | WEB prompt/status text mentions 15 s; CH8 text stays 3 s |

## Offline tests
- `test_web_release_window.py` — Owner window binding
- `pixhawk/test_ugv_brake.lua` — absolute 15 s even with KEEP
- Existing `test_service_owner.py` / control-source gates — lease & no re-RELEASE

## Install (requires separate OK; no RELEASE)
See `install-web-release-15s.sh`. Updates Owner bench link + HMI brakes.js; Lua via existing FTP helper after Owner.