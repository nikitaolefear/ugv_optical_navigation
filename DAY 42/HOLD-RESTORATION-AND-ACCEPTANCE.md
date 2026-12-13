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
