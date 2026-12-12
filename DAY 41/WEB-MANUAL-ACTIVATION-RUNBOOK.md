# DAY 41 — WEB MANUAL ACTIVATION RUNBOOK

**READY FOR WEB MANUAL ADMISSION — NO.** The offline package is in `WEB-MANUAL-FINAL-PACKAGE.md`. No live window was opened. `BRAKE_SERVICE_REQUIRED` stays in force.

## Current state

HOLD-only Owner, `--brake-hold-only`, `--externalnav-observe-only`, no `--isolated-brake-cycle`. RELEASE returns `BRAKE_SERVICE_REQUIRED`. Production launcher `start_hold_only.py` cannot select WEB MANUAL. Starting a second Owner is forbidden.

## Order

1. Full FC readback and active Lua hashes from `FULL-FC-READBACK.md`.
2. Parameter transition from `WEB-MANUAL-PROFILE-TRANSITION.md`. Service `3` first, then apply-only `0`. Each write needs a new readback. This does not activate the Lua branch.
3. Lua restart from `LUA-RESTART-PROCEDURE.md`. Rover 4.7.2 command `MAV_CMD_SCRIPTING` `42701`, `param1=3`. PWM must be `999/999` before and after. No FC reboot. No `SCR_ENABLE` write. No retry.
4. Active profile confirmation from `ACTIVE-LUA-PROFILE-VERIFICATION.md`. The candidate must already be the file on the FC. Confirmation is a fresh `UGVB_PROFILE` text for the requested branch. Parameter match, file hash, and `COMMAND_ACK` are not that confirmation. A missing, stale, or incorrect text prints `ACTIVE_PROFILE_UNCONFIRMED`. RELEASE stays blocked. The observation is not retried. The candidate is not deployed by this runbook.
5. Launcher installation from `WEB-MANUAL-INSTALL-MANIFEST.json`, only after the branch is confirmed and under a separate admission.
6. WEB MANUAL Owner start. If `BRAKE_SERVICE_REQUIRED` remains, stop.
7. Physical brake card, then HOLD-only return.

## Return to HOLD-only

1. APPLY. Operator confirms both mechanisms physically clamped.
2. `to-hold-only` writes apply-only `1`, then service `0`, each with readback.
3. Lua restart with profile `hold-only`, same physical gates. Then confirm APPLY-only from a fresh `UGVB_PROFILE APPLY_ONLY` text.
4. Roll the launcher back to the saved HOLD-only drop-in. Start `start_hold_only.py`. Run `check_hold_only.py`.
5. Expected final state: HOLD/DISARMED, one serial owner, PWM `999/999`, STOP and inhibit active, movement false, `BRAKE_SERVICE_REQUIRED`, both brakes physically applied.

## Recovery

Do not retry a failed write or a failed restart. APPLY if the link still works. Use the independent STOP if control is lost. Keep the rover fixed and keep inhibit. Restore the HOLD-only Owner. Run `recover-hold-only` only under a new admission. Do not use STOP RESET to resume. Do not roll back Stage B. Do not remove inhibit.

## Why admission stays closed

The full readback has not been run on this boot. Active Lua hashes are unconfirmed. The observability candidate is not accepted for deployment and is not on the FC. The Lua restart has not been run. No fresh `UGVB_PROFILE` text has been observed. The launcher is not installed. `BRAKE_SERVICE_REQUIRED` remains.
