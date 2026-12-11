# ЗВІТ CURSOR | DAY 36 — STARTUP STATE CHECK

**When:** 2026-12-07T09:26Z–09:29Z (read-only)  
**Host:** `ugvs2@192.168.110.60`  
**Tool:** existing `DAY 31/integration/record_hold_stability.py` one-shot `--sample-preflight`, plus read-only `journalctl -k -b`, `lsusb`, and one GET of the already published Owner optical snapshot.  
**Main:** local `main` = `origin/main` = `da29dd7d69333b7055c2aa26d1040a291973d80e` (confirmed after `git fetch origin main`).  
**Accepted Stage B SHA (not installed):** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`  
**Private log:** `C:\Users\user\Documents\UGV-Day36-secure-20261207\`  
**Pi files written:** none.

## Results

| Check | Value |
|---|---|
| Main SHA | **MATCH** `da29dd7d69333b7055c2aa26d1040a291973d80e` |
| SSH | **OK** — BatchMode publickey, `SSH_OK` |
| Pi uptime | **324.6 s** at the paired sample; boot id `412e064e-06bf-420b-8904-4e24fec9cd56`. Early kernel stamps are `2026-12-04T16:58Z` (clock not yet synced). At 09:29:04Z, `NTPSynchronized=yes`, `TimeUSec=Mon 2026-12-07 09:29:04 UTC` |
| USB enumeration | **OK** — Holybro Pixhawk6C `3162:0053` on `usb 1-2`; `/dev/ttyACM0` and `/dev/ttyACM1`; by-id `usb-Holybro_Pixhawk6C_260025000C51333336373039-if00/if02` |
| USB over-current | **NONE** in this boot's kernel journal (0 matches) |
| USB disconnects | **NONE** after the initial enumeration (0 `disconnect` / bootloader lines) |
| FC reboot evidence | **NONE** — one Pixhawk application enumeration; no bootloader re-entry. `time_boot_ms` 324696 → 326697 (+2001 ms) while Pi uptime 322.6 → 324.6 s |
| FC uptime | **324696 ms** (ATTITUDE and RC_CHANNELS, both fresh) at Pi uptime 322.6 s |
| POWER1 installed | **NOT CONFIRMED** — operator answer required. Not inferred from telemetry |
| Owner PID | **960** — `ugv-hmi.service` active/running, `NRestarts=0`. `ExecMainStartTimestamp` shows the pre-sync clock `2026-12-04 16:58:51 UTC`, same boot as the kernel log |
| Sole serial ownership | **YES** — existing owners helper: sole owner is PID 960 |
| Backend socket | **PRESENT** — `/run/ugv-pixhawk-control/backend.sock` (`ugvs2:ugv-rpc-owner`) |
| HEARTBEAT | **FRESH** — age 0.74 s, then 0.30 s and 0.39 s; `heartbeat_reason=null` |
| MODE | **MANUAL** (`pixhawk_mode=0`) |
| ARM/DISARMED | **DISARMED** (`pixhawk_disarmed=true`) |
| Brake PWM | **999 / 999**, `servo_state=FRESH`, `brake_release=HOLD`, `release_blocker=BRAKE_SERVICE_REQUIRED`, permit absent, web mode `INACTIVE` |
| STOP latch | **LATCHED** (`stop_latch=true`) |
| Movement inhibit | **ACTIVE** — `movement_allowed=false`; inhibit file `-r--r--r-- root:root`, trusted by the existing checker. This is not a physical traction confirmation |
| ExternalNav TX | **OFF** — `tx_enabled=false`, `sent=0`, `nav_bench_tx=false` |
| HTTPS HMI | **OK** — `https://192.168.110.60/login` **200**, verified with `ugv-ca-v2.crt` |
| Optical pipeline | **PUBLISHING** — existing snapshot only, no new capture commanded. `camera_thread_alive=true`, `fault=false`, `pose_fresh=true`, `pose_age_s≈0.07`, `reason=VALID_POSE`, marker 23, `pose_tap` absent, `alignment_verified=false` |
| Physical safety confirmation | **NOT CONFIRMED** |
| Detected faults | **none in this boot** (USB, FC reboot, arm, TX, movement). Historical 35-min HOLD FAIL is not re-run and remains a carried blocker |
| Raspberry Pi modified | **NO** |
| Pixhawk modified | **NO** |

## STARTUP CHECK: PASS

PASS covers the read-only electronic state above. It is not admission for Stage B install, 35-min HOLD, optical 2 m, ARM, RELEASE, or motion.

## Operator confirmation still required

1. Is POWER1 installed?
2. Is traction physically isolated?
3. Are both brakes physically APPLY?
4. Is the platform fixed?

## Constraints honored

No code, parameter, Lua, VESC, ArUco, ExternalNav, EKF3, or HMI changes. No service restart. No SET_MODE, ARM, RELEASE, or motion. ExternalNav TX was not enabled. Stage B was not installed. 35-min HOLD was not started. Optical 2 m was not started. No new camera capture.

КІНЕЦЬ ЗВІТУ CURSOR
