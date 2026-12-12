# DAY41 | HOLD 35MIN ACCEPTANCE RETRY

**CURRENT BOOT HOLD ACCEPTANCE — PASS. LIVE MOTION — BLOCKED.**

One separately admitted 2100-second read-only run. The previous FAIL was left unchanged. The recorder and its 5 s sample-gap limit were not changed. System timers were not disabled. Owner was not restarted. No automatic retry was made.

## Previous FAIL

Windows evidence `C:\Users\user\Documents\UGV-Day41-secure-20261212\startup\day41-hold-single-2100-20261212-125933.jsonl` stayed SHA-256 `71F1DFADB7AB056D0F9D76EC1F6C976E3A8B400582196A0D1020181A8AF7809A` before and after this run.

That earlier run stopped at 1341.474 s with sample gap 9.121 s, acquisition 7.474 s, `systemctl` timeout 3 s, and `HEARTBEAT_STALE`.

## Preflight

- No HOLD recorder was running on Windows or on the Pi.
- Two idle SSH shells from 192.168.110.7 remained open. Their children were idle `bash` processes. They were not stopped.
- Pi boot `bb644826-93ac-4107-9403-bb0d58db7583`. Owner PID 17157, NRestarts 0, active/running. Throttled `0x0`.
- Fresh baseline: HOLD mode 4, DISARMED, STOP true, movement false, inhibit true, PWM 999/999 fresh, brake HOLD, release contract true, ExternalNav TX false, sent 0, sole serial owner.
- 5MIN USB acceptance remains 212/212 on this boot. Evidence SHA-256 `15D60C33A0AD49836912A717909E9FA0C51C7ED477BD8083072E7165CE052B52`.
- `apt-daily.service`, `apt-daily-upgrade.service`, and `unattended-upgrades.service` were inactive. Next `apt-daily` was 16:13:24 UTC. Next `apt-daily-upgrade` was 2026-12-13 06:31:42 UTC. The 35 min window ended before those timers.
- `check_hold_only.py` returned `ready=false` only because `UGVB_APPLY_ONLY` was not freshly published and no new FC readback was taken. All other checker gates were true. The recorder does not use that stale parameter as a gate. Fresh PWM 999/999 was present on every sample.

## Operator admission

The request admitted one 2100-second run with physical rover fixation, C/D isolation, physical clamp of both brakes, independent STOP, and operator presence.

## Run

Recorder: `DAY 40/hold_local_stream.py`, SHA-256 `73e322b5f574802a7c0bb6297100beb653eb4bc7bfc425e38b1bce29cf1de23b`. Reference commit `88e3cb0ba6b2415f8e5648d9055f8dc18dd837da`. Pinned recorder SHA-256 `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be`. Observer SHA-256 `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12`.

| Item | Result |
| --- | --- |
| Start / end / post UTC | 2026-12-12 13:53:38.769Z → 14:28:38.987Z, post 14:28:39.217Z |
| Duration | **2100.230 s** |
| Valid samples | **1051 / 1051**, post snapshot PASS, SSH exit 0 |
| Max sample gap | **2.239 s**, limit 5 s |
| Max HEARTBEAT age | **0.885 s** |
| Owner PID | **17157**, unchanged |
| NRestarts | **0** |
| FC uptime | 5533923 → 7633923 ms, no regression |
| USB errors | **0** |
| Safety gates | HOLD, DISARMED, STOP, movement blocked, inhibit, PWM 999/999, release contract, TX off, sole serial owner, journal covered |
| Evidence SHA256 | `c7e4ed7e188f61a96f755e53dae6893a2fe75c493e30d1d26c446b9abaa91b2d` |

Checkpoints 5, 10, 15, 20, 25, 30, and 35 min passed on samples 151, 301, 451, 601, 751, 901, and 1051.

Private JSONL: `C:\Users\user\Documents\UGV-Day41-secure-20261212\hold-retry\day41-hold-retry-2100-20261212-155337.jsonl`.

Pi boot and Owner PID were unchanged after the run. Maintenance services stayed inactive. No ARM, movement, RELEASE, STOP RESET, PARAM_SET, SET_MODE, inhibit removal, ExternalNav TX, WEB MANUAL activation, Stage C/D installation, or Git operation on the Pi was performed.

LIVE MOTION: BLOCKED.
