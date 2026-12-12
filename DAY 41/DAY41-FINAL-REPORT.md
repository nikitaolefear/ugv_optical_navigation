# ЗВІТ CURSOR | DAY41 FINAL CLOSURE

Дата: 12.12.2026.

Documentary closeout. No new development, audit, acceptance test, PARAM_SET, Lua deployment, ARM, movement, RELEASE, STOP RESET, inhibit removal, safety bypass, main merge, force push, or branch deletion. Pi and Pixhawk were not powered off.

## Completed work

DAY41 produced startup recovery, current-boot USB/HOLD evidence, D6.12 independent FAIL, D6.13 offline corrections, WEB MANUAL preparation and later offline re-acceptance, live FC parameter readback that fail-closed on MAVFTP listing, MAVFTP parser acceptance, Lua completeness split, SD inventory method acceptance, SD execution BLOCKED for missing hardware, and offline real traction implementation plus production integration. Historical FAIL and BLOCKED results are unchanged.

CURSOR №2 closeout is preserved at `96164f74be12c864a1a490d2c07b646319862adf` on `backup/ugv-day41-20261212-cursor2`.

No DAY41 CODEX LOCAL or CODEX CLOUD branch was found on `origin`. Last CODEX LOCAL closeout remains `backup/ugv-day40-20261211-local-codex` at `158d45cd7fa420a4f6519ea38c9f47464570e3a1`.

## Result table

| Item | SHA / evidence | Verdict |
|---|---|---|
| Startup acceptance | `c25b93194e8415af1bb4259a31dd6d42a09aa5d5` | Startup FAIL on MANUAL; later HOLD restored |
| 5MIN USB | evidence `15d60c33a0ad49836912a717909e9fa0c51c7ed477bd8083072e7165ce052b52` | 212/212 PASS |
| 35MIN HOLD initial | evidence `71f1dfadb7ab056d0f9d76ec1f6c976e3a8b400582196a0d1020181a8af7809a` | FAIL, preserved |
| 35MIN HOLD retry | `c74ce9764eeaab118b5ddcb5c383d9c29386d0b4` | PASS 1051/1051, 2100.230 s, max gap 2.239 s, USB errors 0 |
| Stage B | IPC `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf` | Installed, ACCEPTED. Fresh phase unread without sudo at closeout |
| D6.12 independent | `ec5fccda2db02851d5e3beb0693c66c4d85bd962` | FAIL |
| D6.13 corrections | `4adff5ee5730c003fe5684342976be0fb820caa0` | Offline candidate. Independent D6.13 acceptance not recorded. Not installed |
| WEB MANUAL preparation | `1413b46624555397b176dabe61e3127e416cee4e` | Prepared, not installed |
| WEB MANUAL independent | `e6fcc53ee0496f170a9d39b1b2ba16086a7a000e` | FAIL |
| Freshness fix | `a4ee0bb6dfa93bda04d7d80e618804271a50efd6` | Offline fix |
| Remaining blockers fix | `9296d5c4e549d38a2e95c3f61057d94131df2d57` | Offline fix |
| WEB MANUAL final re-acceptance | `bf769b40f7f5362bc01b0d35456e4f3f8c410493` | Offline PASS. Live activation NO |
| Full live FC readback | `60e88ed7d49bff4e2398bcccc54764f6efe575ec` | FAIL. Seven parameters confirmed |
| MAVFTP parser fix | `bb701521a7c4989c50b54909b98efa3a0cb54a08` | Candidate |
| MAVFTP independent | `eef1e736ce7c092831bb8474301e1b7eadfb0ec2` | Parser PASS. Full readback BLOCKED |
| Lua directory completeness | `e01561e3c77fb4b99977661b43f8eb65b473c9bc` | Completeness via MAVFTP UNPROVABLE |
| SD inventory acceptance | `242ebc9b909c450a4aa8e88df7bd4c5faac44059` | Method PASS |
| SD inventory execution | this closeout | BLOCKED. No reader, no write-block |
| Real traction implementation | `7c791d5c2a30956444c79960e7342495b9243518` / pin `f5d121c68c2d2165e08b7757b3ae36bfc3824e0d` | Offline YES. 21/21 |
| Production traction integration | `b01f16f7a75bbd23e43f7efee1465a471fa70ced` | Offline YES. Developer 43/43 PASS. Not installed |
| Traction independent acceptance | none | NOT RUN. No SHA |

Pinned retry facts remain: `c74ce9764eeaab118b5ddcb5c383d9c29386d0b4`, 1051/1051 PASS, 2100.230 s, max gap 2.239 s, USB errors 0.

## Final Pi/FC snapshot

Read-only SSH at 2026-12-12T16:11:20Z. Exclusive serial window not opened. FC readback not repeated. 5MIN/35MIN not rerun.

| Field | Value |
|---|---|
| Pi boot ID | `bb644826-93ac-4107-9403-bb0d58db7583` |
| Kernel | `6.18.34+rpt-rpi-2712` |
| FC uptime | 13812923 ms, ATTITUDE and RC agreed, no regression from 8609923 ms at 14:44:54Z |
| Owner PID | 125125 |
| Services | ugv-hmi, ugv-command-gateway, ugv-hmi-auth active/running |
| NRestarts | 0 / 0 / 0 |
| Stage B phase | UNREADABLE_WITHOUT_SUDO. Last confirmed ACCEPTED on this boot at live readback restore |
| HOLD/DISARMED | mode 4, DISARMED true, heartbeat age 0.219 s |
| STOP latch | true |
| Trusted inhibit | present |
| Movement permission | false |
| PWM | 999/999 FRESH, command APPLY |
| Mechanical brakes | UNCONFIRMED |
| ExternalNav TX | false, sent 0 |
| Sole serial ownership | owners `[125125]` on Pixhawk if02 |
| Disk available | 3428466688 bytes |
| Temperature | 56.5 C, throttled `0x0` |
| Live recorder / exclusive units | none found |
| sudo -n | password required |

Windows snapshot files:

- `day41-final-snapshot-20261212.txt` SHA256 `9d71597b6b81901d497ab847be9cbb1b7200dd6187aa0a41b97c6560c05fcd1f`
- `day41-final-snapshot-owner-get-20261212.txt` SHA256 `6b7cbcb8c826bfc425f3b9cbfe968e8211558004c2f98f25edcace2470754ea1`
- `day41-final-snapshot-pwm-uptime-20261212.txt` SHA256 `75302c2263a594fb7428a641be64dbec0c737eb0fa82ec291090394c2ee97484`

## Safety state

Software snapshot: HOLD, DISARMED, STOP latched, inhibit present, movement blocked, TX off, sole Owner, no live recorder.

Operator must still confirm: rover immobile, both brakes physically clamped, traction physically isolated, no active mission.

PWM APPLY is not physical clamp.

## Safe shutdown procedure

Do not power off until the operator confirms the safety state above.

1. Leave HOLD, DISARMED, STOP, inhibit, and clamped brakes unchanged.
2. Confirm no recorder, exclusive readback, or mission process is running.
3. Confirm C/D remain isolated and STOP remains in reach.
4. After explicit operator confirmation only: shut down the Raspberry Pi with the normal `sudo shutdown -h now` from the operator SSH session.
5. After Pi halt, remove rover power, including Pixhawk USB if it remains powered.
6. Do not release brakes. Do not RESET STOP. Do not reboot as a substitute for halt.

This closeout does not execute shutdown.

## Remaining blockers

Software:

- Live Lua identity UNCONFIRMED.
- SD inventory live run BLOCKED.
- Traction independent acceptance NOT RUN.
- Traction and WEB MANUAL not installed.
- D6.13 not independently accepted and not installed.
- `check_hold_only.py` default `ready=false` without fresh Owner `UGVB_APPLY_ONLY`.

Hardware:

- SD card reader absent on this PC.
- Confirmed SD hardware write-block absent.
- Physical L/R brake confirmation still required.
- `BRAKE_POSITION_SENSOR_ABSENT`.

## DAY42 critical path

See `DAY 41/DAY42-FIRST-MOTION-CRITICAL-PATH.md`. First motion remains blocked until the listed admissions.

## GitHub

Backup branch: `backup/ugv-day41-20261212-final`.

Feature branches listed in `DAY 41/DAY41-COMMIT-INDEX.md` stay in place.

Published closeout SHA: `df78d09410eb3bf1f3fddd8632b0b59a6c9813ac`.

---

## ЗВІТ CURSOR | DAY41 FINAL CLOSURE

Дата: 12.12.2026.

- Completed work: DAY41 startup, USB/HOLD, D6.12/D6.13, WEB MANUAL, live FC readback, MAVFTP, Lua completeness, SD inventory method, SD execution BLOCKED, offline traction implementation and integration, CURSOR №2 closeout preserved.
- Accepted components: Stage B installed ACCEPTED; 5MIN USB PASS; 35MIN HOLD retry PASS; MAVFTP parser PASS; SD inventory method PASS; WEB MANUAL offline re-acceptance PASS.
- Unaccepted candidates: D6.13 `4adff5ee…`; traction `b01f16f7…`; WEB MANUAL live activation; SD live inventory.
- Failed attempts preserved: startup MANUAL FAIL; 35MIN HOLD initial FAIL; WEB MANUAL independent FAIL; D6.12 independent FAIL; live FC readback FAIL; SD execution BLOCKED.
- D6.13 status: offline corrections published at `4adff5ee5730c003fe5684342976be0fb820caa0`. Independent acceptance not recorded. Not installed.
- WEB MANUAL status: offline final re-acceptance PASS at `bf769b40f7f5362bc01b0d35456e4f3f8c410493`. Live activation NO. Historical independent FAIL `e6fcc53e…` unchanged.
- FC readback status: live window FAIL at `60e88ed7d49bff4e2398bcccc54764f6efe575ec`. Seven parameters confirmed. Lua unread. HOLD restored.
- SD inventory status: method PASS at `242ebc9b909c450a4aa8e88df7bd4c5faac44059`. Execution BLOCKED. No reader, no write-block.
- Traction integration status: offline candidate `b01f16f7a75bbd23e43f7efee1465a471fa70ced`. Developer 43/43 PASS. Not installed. Not live-ready.
- Traction independent acceptance: NOT RUN. No published SHA or verdict.
- Physical brake status: NOT RUN. PWM 999/999 APPLY. Mechanical state UNCONFIRMED.
- Final Pi/FC snapshot: boot `bb644826-93ac-4107-9403-bb0d58db7583`, Owner 125125, FC uptime 13812923 ms, HOLD/DISARMED, 16:11 UTC.
- Safety state: STOP latched, inhibit present, movement blocked, TX off, sole serial owner. Physical clamp and C/D isolation need operator confirmation.
- Windows evidence: `C:\Users\user\Documents\UGV-Day41-secure-20261212\`
- GitHub branches preserved: all DAY41 feature refs in `DAY41-COMMIT-INDEX.md`. `main` unchanged.
- Backup branch: `backup/ugv-day41-20261212-final`
- Final GitHub SHA: `df78d09410eb3bf1f3fddd8632b0b59a6c9813ac`
- Remote verification: `origin/backup/ugv-day41-20261212-final` matched `df78d09410eb3bf1f3fddd8632b0b59a6c9813ac`
- Working trees status: DAY41 feature worktrees clean except `stage-b-install-day40` untracked `DAY 41/FULL-FC-READBACK-AND-BRAKE-PREPARATION.md` and `DAY 41/full_fc_readback.py`, left untouched.
- Remaining software blockers: live Lua inventory; traction independent acceptance; uninstalled WEB MANUAL / D6.13 / traction; default HOLD checker publication gap.
- Remaining hardware blockers: SD reader; hardware write-block; physical L/R brake confirmation; `BRAKE_POSITION_SENSOR_ABSENT`.
- DAY42 critical path: startup → SD inventory after hardware → physical brakes → traction blockers → admitted install → optical 2 m → first controlled run.

ALL DAY41 WORK SAVED: YES.

GITHUB BACKUP VERIFIED: YES.

READY FOR SAFE SHUTDOWN: YES, after operator confirmation of physical brakes and isolation. Power-off not executed.

READY FOR DAY42: YES.

LIVE MOTION: BLOCKED.

КІНЕЦЬ ЗВІТУ CURSOR | DAY41
