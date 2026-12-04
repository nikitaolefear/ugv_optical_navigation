# ЗВІТ CURSOR | DAY 35 — OPERATOR-ASSISTED READBACK

**When:** 2026-12-04T09:56:09Z stop → 09:56:56Z exclusive readback → 09:57:11Z start attempt  
**Baseline prior:** `4edf29a670551510fdafcbbf890810e13b351cd3`  
**Accepted Stage B (not installed):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`

## RESULT: FAIL (Owner restore ABORT)

Exclusive Readback/Lua **succeeded**. Staff Owner **did not** return to active after operator `systemctl start` — stale Unix socket. Testing stopped. Keep physical C/D isolation, fixation, APPLY brakes, STOP ready.

## Operator admission / physical safety

- **YES** — exclusive Readback/Lua, max 5 min Owner-down  
- **YES** — C/D isolated, platform fixed, APPLY both brakes, STOP available  

## Service window

| Item | Value |
|---|---|
| Owner stop | **OK** — `inactive`, MainPID=0 @ ~09:56:09Z |
| Exclusive serial | **OK** — if02 owners=`[]` before/after readback |
| Window duration | **~47 s** stop→readback done (well under 5 min); start @ 09:57:11Z |
| Tools | pymavlink/`mavftp` on `/dev/ttyACM1` (same stack as `web-direct-lua-install.py` read path); temp `/tmp` script removed |

## Fresh exclusive parameters (not Owner cache)

| Param | Actual | Expected (HOLD-only) | Match |
|---|---|---|---|
| `UGVB_APPLY_ONLY` | **1.0** | 1 | **YES** |
| `UGVB_SERVICE` | **0.0** | 0 | **YES** |
| `INITIAL_MODE` | **0.0** | document (MANUAL boot) | documented |
| `MODE_CH` | **6.0** | document | documented |
| `FS_ACTION` | **0.0** | document | documented |

Heartbeat during window: Rover DISARMED, `custom_mode=0` (MANUAL).

## Lua

| Item | Value |
|---|---|
| Path | `/APM/scripts/ugv_brake.lua` |
| Bytes | 11126 |
| SHA256 | `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf` |
| HOLD-only ref match | **YES** (`DAY 30` / Stage B *reference*) |
| Stage B *candidate* match | **NO** (`e94c97c5…` not installed — correct for this gate) |
| Lua compliance | **PASS** vs current HOLD-only profile |
| Parameter compliance | **PASS** APPLY_ONLY=1 / SERVICE=0 |

## Detected discrepancies

1. **Blocking restore:** `ugv-hmi.service` start → `OSError: [Errno 98] Address already in use` on `/run/ugv-pixhawk-control/backend.sock` (stale socket left after stop; still present, owned by ugvs2, no listener).  
2. After failed start: `ActiveState=failed`, MainPID=0, serial owners=[], API :8084 refused.  
3. `check_hold_only` **not run** — Owner not active.

## Owner restore

| Check | Value |
|---|---|
| Owner restored | **NO** (`failed`) |
| Owner PID before/after | **959 → 0** |
| Sole serial ownership | N/A (no Owner); if02 owners=`[]` |
| Heartbeat | **unavailable** (API down) |
| MANUAL/DISARMED | last exclusive HB: MANUAL/DISARMED; post-start unverified via Owner |
| Brake PWM | unverified post-start (API down) |
| STOP/Inhibit | inhibit still `444 root:root`; STOP latch via Owner unverified |
| Movement allowed | unverified |
| ExternalNav TX | unverified |
| USB faults | none observed in window |
| FC reboot | none observed in window |
| check_hold_only | **NOT RUN** |

## Operator recovery (do not skip physical isolation)

```bash
ls -l /run/ugv-pixhawk-control/backend.sock
rm -f /run/ugv-pixhawk-control/backend.sock
sudo systemctl start ugv-hmi.service
systemctl show ugv-hmi.service -p ActiveState,MainPID --no-pager
```

Then reply **OWNER START CONFIRMED** for a restore-only recheck (separate from new stages).

## Ready for 35-min HOLD

**NO** — Owner not restored; HOLD gate closed.

## GitHub

- GitHub push: DONE
- Remote commit SHA: 7052b653834dcede0a1f56a6a4c080c0894e962d  

КІНЕЦЬ ЗВІТУ CURSOR
