# ЗВІТ CURSOR | DAY 35 — OPERATOR-ASSISTED READBACK

**When:** 2026-12-04T09:56:09Z stop → 09:56:56Z exclusive readback → 09:57:11Z start fail → restore-only 10:00:28Z  
**Baseline prior:** `4edf29a670551510fdafcbbf890810e13b351cd3`  
**Accepted Stage B (not installed):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`

## RESULT: PASS (readback + restore-only)

Exclusive Readback/Lua **PASS**. First `systemctl start` failed on stale `backend.sock` (interim ABORT). Operator cleared socket and restarted. Restore-only recheck **PASS**. `check_hold_only` executed: `ready=false` solely because flight mode is MANUAL (not HOLD); all other checks **true**. No second param/Lua readback. 35-min HOLD not started.

## Operator admission / physical safety

- **YES** — exclusive Readback/Lua, max 5 min Owner-down  
- **YES** — C/D isolated, platform fixed, APPLY both brakes, STOP available  

## Service window

| Item | Value |
|---|---|
| Owner stop | **OK** — `inactive`, MainPID=0 @ ~09:56:09Z |
| Exclusive serial | **OK** — if02 owners=`[]` before/after readback |
| Window duration | **~47 s** stop→readback done (under 5 min) |
| Tools | pymavlink/`mavftp` on `/dev/ttyACM1`; temp `/tmp` artifacts removed |

## Fresh exclusive parameters (not Owner cache)

| Param | Actual | Expected (HOLD-only) | Match |
|---|---|---|---|
| `UGVB_APPLY_ONLY` | **1.0** | 1 | **YES** |
| `UGVB_SERVICE` | **0.0** | 0 | **YES** |
| `INITIAL_MODE` | **0.0** | document (MANUAL boot) | documented |
| `MODE_CH` | **6.0** | document | documented |
| `FS_ACTION` | **0.0** | document | documented |

## Lua

| Item | Value |
|---|---|
| Path | `/APM/scripts/ugv_brake.lua` |
| Bytes | 11126 |
| SHA256 | `b28b96418fbd8fd42ea688d2047123a1053da149b60b5f7e11144cb60c2787bf` |
| HOLD-only ref match | **YES** |
| Stage B candidate match | **NO** (expected — Stage B not installed) |
| Lua / parameter compliance | **PASS** |

## Detected discrepancies

1. Interim: first start hit stale `/run/ugv-pixhawk-control/backend.sock` (`Address already in use`) — cleared by operator.  
2. Flight mode remains **MANUAL** (`pixhawk_mode=0`); `check_hold_only.hold_disarmed` false until separate HOLD admission.

## Owner restore (first attempt — historical)

Failed @ 09:57:11Z — see journal `Address already in use`. PID 959 → 0.

## Restore-only recheck (2026-12-04T10:00:28Z)

| Check | Value |
|---|---|
| Owner restored | **YES** — active, PID **33490**, Result=success, NRestarts=0 |
| Sole serial ownership | **YES** — if02 owners=[33490] |
| Heartbeat | **FRESH** (~0.77 s) |
| MANUAL/DISARMED | **YES** |
| Brake PWM | **999/999** FRESH APPLY; `brake_release=HOLD` |
| STOP/Inhibit | STOP latched; reset_available=false; inhibit 444 root:root |
| Movement allowed | **false** |
| ExternalNav TX | **OFF**, sent=0 |
| USB faults | **0** |
| FC reboot | **0** |
| check_hold_only | `--operator-apply-only-readback 1` (prior exclusive APPLY_ONLY=1) |
| check_hold_only ready | **false** (`hold_disarmed` only) |
| other checks | all **true** (incl. `fc_apply_only`, fixed boot HOLD-only profile) |
| Ready for 35-min HOLD | **NO** (needs separate HOLD admission) |

## GitHub

- GitHub push: DONE
- Remote commit SHA: 448ee4dc78958bc044b38c6db38e04fab719cb5d  

КІНЕЦЬ ЗВІТУ CURSOR
