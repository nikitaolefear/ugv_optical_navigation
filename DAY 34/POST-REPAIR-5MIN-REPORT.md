# ЗВІТ CURSOR | DAY 34 — POST-REPAIR 5 MIN

**Window:** 2026-12-03T15:09:30.454Z → 2026-12-03T15:14:29.955Z (wall ≈ 299.5 s)  
**Tool:** `DAY 31/integration/hold_stability_recorder.py --duration-s 300` (read-only SSH)  
**Host:** `ugvs2@192.168.110.60`  
**Accepted Stage B SHA (unchanged):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Evidence:** `DAY 34/post-repair-5min/observe-300s-summary.json` (+ local JSONL under Documents)

## Operator gate

- Power repair confirmed by operator (task handoff to Cursor).
- Observation is read-only; no ARM / RELEASE / motion / ExternalNav TX / Stage B / service restarts.
- Throughout window: `stop_latch=true`, `movement_allowed=false`, brake `HOLD` / PWM APPLY-side 999 µs.

## Metrics

| Check | Result |
|---|---|
| Observation duration | **299.5 s** wall; **204/204** OK samples (~1.5 s SSH cadence) |
| USB over-current | **NONE during window** (dmesg tail unchanged; only historical 12:47 lines) |
| USB disconnect/reconnect | **NONE** (`tty_acm` stable `/dev/ttyACM0\|/dev/ttyACM1\|`) |
| Pixhawk reboot | **NONE** (`fc_time_boot_ms` monotonic; 0 decreases) |
| FC uptime start/end | **8540659 → 8839660** ms (Δ ≈ 299 s) |
| Heartbeat | **OK** age min/max **0.006 / 1.000** s; stale>1.5 = **0** |
| Owner PID | **956** (constant); Pi boot_id unchanged |
| Serial ownership | **sole** — `fuser` `/dev/ttyACM1` → PID **956** only; ACM0/ACM1 present (Pixhawk6C) |
| Flight mode | **MANUAL** (`pixhawk_mode=0`) |
| ARM status | **DISARMED** (`pixhawk_disarmed=true`) |
| Brake PWM | **servo5=999, servo6=999**, `servo_state=FRESH`, `brake_release=HOLD` |
| STOP/Inhibit | **STOP latched**; `movement_allowed=false`; inhibit `444 root:root` |
| ExternalNav TX | **OFF** (`tx_enabled=false`, `sent=0`) |
| Journal coverage | Kernel journal readable; **0** USB/over-current/disconnect lines in observation window; dmesg USB tail **unchanged** |
| Abort events | **0** |

## RESULT: PASS

No USB over-current, disconnect, FC reboot, or required-telemetry loss during the 5-minute post-repair window.

**Next stage:** not started (manual gate only). Still no Stage B live install.

КІНЕЦЬ ЗВІТУ CURSOR
