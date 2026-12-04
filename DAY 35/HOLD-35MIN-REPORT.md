# ЗВІТ CURSOR | DAY 35 — 35-MIN HOLD STABILITY

**Window:** 2026-12-04T10:47:16.597Z → 2026-12-04T11:22:17.562Z (wall **2100.97 s**)  
**Tool:** `DAY 31/integration/hold_stability_recorder.py --duration-s 2100`  
**Admission:** operator physical C/D isolation, fixation, APPLY both brakes, STOP, 35-min permit  
**Prior tip:** `dc2d94baf2018181ba9c78273913a789fa012ada`  
**Accepted Stage B (not installed):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`

## RESULT: FAIL

Safety criteria violated during the continuous window (USB reconnect / FC reboot / HOLD not retained). Observation completed for evidence; **no auto-retry**. Stage B **not** ready.

## Operator admission / physical safety

- **YES** — 35-min read-only observation  
- **YES** — C/D isolated, platform fixed, APPLY both brakes, independent STOP  

## Metrics

| Item | Value |
|---|---|
| Observation duration | **2100.97 s** (≥2100) |
| Total samples / OK | **1419 / 1419** |
| Pi reboot | **0** (boot_id unchanged `dfc91a3b-…`) |
| USB over-current | **YES in kernel journal** during window (`#5` @ 11:15:32Z, `#6` @ 11:20:51Z) — FAIL |
| USB disconnect/reconnect | **YES** — recorder `usb_reconnect_or_tty_change`×13; journal disconnects @ 10:59, 11:15, 11:20 (+ BL/app cycles) |
| FC reboot | **YES** — `fc_time_boot_ms` decreases **4**; start/end **847644 → 78645**; Pixhawk6C-BL→app in journal |
| FC uptime start/end | **847644 → 78645** ms (not monotonic) |
| Heartbeat max age / stale>1.5 | **0.999 s / 0** |
| Owner PID start/end | **39003 / 39003** |
| Owner restarts | **0** |
| Sole serial ownership | end owners=[39003]; mid-window tty flapped `""` / ACM0-only / ACM0+ACM1 |
| HOLD throughout | **NO** — modes seen `{0, 16, None}`; first sample already **mode 0** (preflight @10:11 was HOLD=4; lost before/at window) |
| DISARMED throughout | **NO** — `pixhawk_disarmed` saw `False` and `True` |
| Brake PWM | mostly 999/999; gaps `None` / `NOT_RECEIVED` during USB loss |
| STOP/Inhibit | STOP latched **True** throughout; inhibit `444 root:root` |
| Movement allowed | **false** throughout |
| ExternalNav TX | **OFF**, sent=0 throughout |
| HMI availability | HTTPS `/login` **200** at end |
| Journal coverage | kernel journal readable; USB/over-current/BL events captured end-of-window |
| Final check_hold_only | **ready=false** (`hold_disarmed=false`; mode not HOLD) |

## First deviations (recorder)

1. **10:49:20Z** — `mode_change` + `usb_reconnect_or_tty_change`  
2. Repeated tty flaps / mode changes @ **10:59**, **11:15**, **11:20** aligning with journal disconnect + over-current + bootloader cycles  

## Detected defects

1. Recurring **USB over-current** on Pi ports during HOLD stability window (hardware power path).  
2. Repeated **Pixhawk USB disconnect / BL / re-enumerate** → FC reboot → mode loss (MANUAL / other).  
3. HOLD **not retained** for full 2100 s (already MANUAL at first sample of this run).  
4. Prior known: stale `backend.sock` after Owner stop (not exercised this window).  

## Artifacts

- Windows private: `C:\Users\user\Documents\UGV-Day35-secure-20261204\hold-35min\` (full JSONL + journals)  
- Repo: `DAY 35/hold-35min/observe-2100s-summary.json`, `observe-2100s-events.jsonl`, `WINDOWS-SHA256SUMS.txt`  

## Ready for Stage B installation

**NO**

## GitHub

- GitHub push: DONE
- Remote commit SHA: df7e4cd3368a35b4b417a4ce22c7aecc811f44af  

КІНЕЦЬ ЗВІТУ CURSOR
