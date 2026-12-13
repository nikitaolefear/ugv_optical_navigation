# DAY42 — HOLD RESTORATION AND ACCEPTANCE

**CURRENT BOOT HOLD ACCEPTANCE — BLOCKED. LIVE MOTION — BLOCKED.**

Startup baseline d704f94c9b2607e8f238ebcfd45359d420312761. Pinned SSH confirmed boot a4172e74-6f6b-43ab-b707-b104b6d91696, Owner PID 962 and NRestarts=0. Latest DAY42 read-only safety state was MANUAL/DISARMED, fresh commanded PWM999/999, STOP and trusted inhibit active, movement and RELEASE blocked, ExternalNav OFF/0. No change to the live state was made in this task.

| Gate | Result |
|---|---|
| sudo / Stage B phase | sudo -n true returned password required on all three checks. Historical phase ACCEPTED; fresh root-file readback unavailable. |
| Operator admission | Fresh exclusive-window admission requested with operator-side sudo -v and confirmation of all physical conditions. Confirmation pending at report time. |
| FC readback / Owner restoration / MANUAL → HOLD | NOT RUN. No service stop, serial access or mode change. |
| 5MIN USB / 35MIN HOLD | NOT RUN. No evidence samples, gap measurement or new USB verdict. |
| Pinned recorder | DAY40 single-SSH adapter matches SHA256 73e322b5f574802a7c0bb6297100beb653eb4bc7bfc425e38b1bce29cf1de23b. Recorder and observer hashes match the accepted pins. Threshold remains 5 s. |
| Maintenance | Read-only preliminary timer list showed tmpfiles-clean 11:21:55 UTC, logrotate 11:39:02 UTC and apt-daily-upgrade 11:59:15 UTC. No jobs were running then. Check timers and active jobs again immediately before the 2100-second window. No timer settings were changed. |

Next: operator runs sudo -v in their existing Pi SSH terminal and confirms platform fixed, C/D physically isolated, both mechanisms clamped, reachable independent STOP and operator present, with explicit permission to stop and restore Owner for the two-parameter readback. Then verify ACCEPTED and continue from the [accepted DAY41 sequence](../DAY%2041/RESTORE-HOLD-AND-FC-READBACK.md). Separate admissions remain required for the single HOLD transition and both recorder windows. Do not repeat a failed recorder automatically.

No new live acceptance evidence files were produced. Original [DAY42 startup evidence](STARTUP-READINESS.md) remains private on Windows. No code changes, merge or Pi Git operations.

## Continued execution — HOLD restored

The operator refreshed sudo and separately admitted exclusive readback and one MANUAL → HOLD transition. sudo -n true and live phase ACCEPTED were confirmed. The accepted two-parameter tool returned APPLY_ONLY=1.0 and SERVICE=0.0 from 1/1 at 11:30:56 UTC, exit 0. Owner 962 → 18115, POST_RESTORE_60S_PASS (61.174 s). Windows log SHA256 bc2abd304f47e59a1ef5c60dade4990bc6af196b294b25637efb6b0fd5a64f92.

One SET_MODE attempt target 1 mode 4 at 11:33:17 UTC was confirmed by fresh HOLD/DISARMED heartbeat from 1/1. Owner restored as 20185. The original transition exited 1 on the first generic post-restore snapshot guard. The precise failed assertion was not logged. This result remains FAIL. The subsequent read-only snapshot showed all protections valid and phase ACCEPTED. The accepted restore-only entry point then observed 60.766 seconds, 51 samples all in HOLD/DISARMED, with Owner PID unchanged throughout and no new SET_MODE. RESTORE_ONLY_60S_PASS and pinned HOLD checker ready=true. Fresh PWM999/999, STOP/inhibit active, movement/RELEASE blocked and ExternalNav OFF/0. All three services active/running and zero restarts in the post-restore snapshot. USB events zero in covered recovery samples.

Windows transition journal SHA256 d089cdd1ef9d0e027a2a5f8dab2f4b2d9767ad0ae9cc35540eff5f06a17d6890. Restore-only log SHA256 1662b900dba2f2066ee7b227387522f37322148c8973d284429bc7cc333a26e5. Private evidence remains in C:/Users/user/Documents/UGV-Day42-secure-20261213/startup/.

At this checkpoint the 5MIN USB window is pending fresh admission. The 35MIN window requires its own admission after 5MIN PASS. LIVE MOTION remains BLOCKED.

## 5MIN USB/Pixhawk acceptance — PASS

Separate operator admission confirmed physical restraints, C/D isolation, both brakes clamped, independent STOP and operator presence. At 11:37:42 UTC the fresh preflight passed for unchanged boot a4172e74-6f6b-43ab-b707-b104b6d91696 and sole Owner PID 20185. One unmodified DAY36 recorder run completed with exit 0, elapsed 301.511 s, 206/206 valid samples, max heartbeat age 0.999446 s, FC uptime 1860925 → 2161925 ms without regression. No USB events, resets or Pi/FC reboot were detected. Post-snapshot at 11:42:59 UTC passed, with continuous kernel coverage from the preflight cursor, sole Owner PID 20185, all three units active/running, NRestarts=0, HOLD/DISARMED, fresh PWM999/999, STOP and trusted inhibit active, movement and RELEASE/STOP RESET blocked, ExternalNav OFF/0.

Windows raw evidence: day42-usb-300s-20261213-113742.jsonl in C:/Users/user/Documents/UGV-Day42-secure-20261213/startup/. SHA256 e26b074db1e918fdeb0ccd06839ff8c7bab672ae0db49925d89e550b1eba5091. The 35MIN HOLD window was not started. No repeat, FC readback, SET_MODE or service restart occurred.
