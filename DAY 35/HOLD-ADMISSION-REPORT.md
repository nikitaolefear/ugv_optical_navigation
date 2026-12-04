# ЗВІТ CURSOR | DAY 35 — HOLD ADMISSION

**When:** 2026-12-04T10:03Z (pre-transition assessment; no SET_MODE sent)  
**Prior SHA:** `81fb987e229cd5cd8ea7615d5aa3c35d33f6428f`  
**Accepted Stage B (unchanged / not installed):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`

## RESULT: BLOCKED

No HOLD transition was attempted. The live HOLD-only Owner profile cannot emit `SET_MODE` HOLD under this task’s constraints.

## Pre-check state (read-only)

| Check | Value |
|---|---|
| Owner | active PID **33490** |
| Sole serial | ACM1/if02 owners=**[33490]** |
| Heartbeat | FRESH |
| Flight mode | **MANUAL** (`pixhawk_mode=0`) |
| ARM | DISARMED |
| Brake PWM | 999/999 |
| STOP / movement / TX | latched / false / OFF sent=0 |
| `hold_phase` | IDLE |
| `legacy_control` | DISABLED |

## Operator admission / physical safety

| Item | Status |
|---|---|
| Separate HOLD admission | **Not consumed** — transition not executed |
| Physical C/D isolation / fixation / APPLY / STOP | **Not re-confirmed in this message** (required before any future SET_MODE) |

## Mode transition

**Not executed.**

### Why BLOCKED (mechanism)

Approved historical path (“one staff `SET_MODE` HOLD via `hold_sender`”) conflicts with today’s hard limits:

1. **Live Owner has bench HOLD disabled.**  
   Cmdline is HOLD-only (`--brake-hold-only`, `--functional-brake-boot-id`, **no** `--enable_bench_hold`).  
   In `hold_runner.py`, `maintenance_hold()` raises `OSError('Bench HOLD disabled')` when `enable_bench_hold` is false.  
   HoldBench therefore cannot send `MAVLink_set_mode_message(..., custom_mode=4)`.

2. **No Owner HTTP API for flight-mode SET_MODE.**  
   `/api/hold`, `/api/set-mode`, `/api/navigation-hold`, `/api/ch6-mode-change` → 404 on this profile.

3. **Exclusive-if02 `hold_sender` window requires Owner stop** (Codex HOLD-STABILITY-PREFLIGHT §“Один перехід у HOLD”).  
   This task forbids: stop/restart Owner; second serial owner; new code.

4. Changing `INITIAL_MODE` / enabling bench HOLD via restart would violate “do not change params” / “do not restart Owner”.

| Field | Value |
|---|---|
| Flight mode before/after | **MANUAL / MANUAL** (unchanged) |
| Mode transition | **NOT ATTEMPTED** |
| ARM status | DISARMED |
| Owner PID | **33490** (unchanged) |
| Serial ownership | sole ACM1 → 33490 |
| Heartbeat | FRESH |
| Brake PWM | 999/999 |
| STOP/Inhibit | latched / present |
| Movement allowed | false |
| ExternalNav TX | OFF / 0 |
| USB faults | 0 |
| FC reboot | 0 |
| check_hold_only | **not re-run** (would remain `ready=false` on `hold_disarmed` while MANUAL) |
| All checks | N/A for HOLD gate |
| Ready for 35-min HOLD | **NO** |

## Detected defects (including prior)

### A. Stale `backend.sock` after Owner stop (DAY 35 readback window)

- **Symptom:** After exclusive readback, `sudo systemctl start ugv-hmi.service` failed with  
  `OSError: [Errno 98] Address already in use` binding `/run/ugv-pixhawk-control/backend.sock`.
- **Cause:** Stale Unix socket left after stop (ugvs2-owned; no listener).
- **Recovery (operator):** `rm -f /run/ugv-pixhawk-control/backend.sock` then `systemctl start ugv-hmi.service`.
- **Outcome:** Restore-only recheck **PASS** (PID 33490).  
- **Code change:** **none** (deferred per task).

### B. HOLD-only profile cannot staff-send SET_MODE without Owner stop or profile change

- Documented above; blocks HOLD admission under current constraints.

## Next options (operator choice; not started)

1. **Separate admission** for a short Owner-stop exclusive window to send **one** `SET_MODE` HOLD via existing `hold_sender` stack, then restore Owner (same class as readback window; watch `backend.sock`).  
2. **Separate admission** to temporarily run Owner with approved `--enable_bench_hold` (profile change / restart — out of scope for this task).  
3. Keep MANUAL; do **not** start 35-min HOLD.

## GitHub

- GitHub push: DONE
- Remote commit SHA: 79aa37d744e831e963ab4f1b7cbe4ac0360c3405  

КІНЕЦЬ ЗВІТУ CURSOR
