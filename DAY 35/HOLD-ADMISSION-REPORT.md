# ЗВІТ CURSOR | DAY 35 — OPERATOR-ASSISTED HOLD

**When:** 2026-12-04T10:08:29Z stop → 10:08:37Z one `hold_sender` → 10:09:25Z restore + `check_hold_only`  
**Prior SHA:** `c71075e41ac6f24f6ee238029c772892d2f8397b`  
**Accepted Stage B (not installed):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`

## RESULT: PASS

Ready for 35-min HOLD: **YES** (separate operator admission still required to start the timed window)

## Operator admission / physical safety

- **YES** — exclusive HOLD window ≤5 min; one SET_MODE HOLD only  
- **YES** — C/D isolated, platform fixed, APPLY both brakes, independent STOP  

## Service window

| Item | Value |
|---|---|
| Owner stop | **OK** — inactive, MainPID=0 @ 10:08:29Z |
| Exclusive serial | **OK** — if02 owners=`[]` |
| Backend socket | **stale after stop** (no process) → operator `rm -f` before start |
| Hold sender | existing `stop_latch_test.hold_bench.hold_sender` — **one** SET_MODE custom_mode=4 to (1,1) |
| Window duration | **~56 s** stop→HOLD confirm; restore shortly after (≪5 min) |
| SET_MODE retries | **0** (single send) |

## Mode transition

| Field | Value |
|---|---|
| Flight mode before/after (exclusive HB) | **MANUAL (0) → HOLD (4)** |
| HOLD retained after Owner start | **YES** — Owner API `pixhawk_mode=4` |
| ARM status | **DISARMED** throughout |
| MODE_CH revert | **not observed** in this window |

## Restore / post-checks

| Check | Value |
|---|---|
| Owner restored | **YES** — active PID **39003**, Result=success, NRestarts=0 |
| Owner PID before/after | **33490 → 39003** |
| Serial ownership | sole ACM1 → **39003** |
| Heartbeat | **FRESH** (~0.49 s) |
| Brake PWM | **999/999** FRESH APPLY; `brake_release=HOLD` |
| STOP/Inhibit | STOP latched; reset_available=false; inhibit present |
| Movement allowed | **false** |
| ExternalNav TX | **OFF**, sent=0 |
| USB faults | **0** |
| FC reboot | **0** |
| check_hold_only | `--operator-apply-only-readback 1` |
| check_hold_only ready | **true** |
| All checks | **all true** |

## Detected defects

1. **Stale `backend.sock` after Owner stop** (recurrence of DAY 35 readback defect) — no listener; cleared by operator `rm -f` before successful start. **Code not changed** (deferred).  
2. Live Owner still has bench HOLD disabled for in-service SET_MODE — exclusive-window `hold_sender` remains the staff path used here.

## GitHub

- GitHub push: DONE
- Remote commit SHA: 68c8a10df1c0370412aa8431828fa6cbf3d458f4  

КІНЕЦЬ ЗВІТУ CURSOR
