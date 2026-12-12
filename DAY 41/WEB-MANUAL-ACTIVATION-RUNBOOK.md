# DAY 41 — WEB MANUAL ACTIVATION RUNBOOK

**READY FOR WEB MANUAL ADMISSION — NO.** The parameter transition executable is prepared. It was not run. `BRAKE_SERVICE_REQUIRED` stays in force.

## Current state

HOLD-only Owner, `--brake-hold-only`, `--externalnav-observe-only`, no `--isolated-brake-cycle`. RELEASE returns `BRAKE_SERVICE_REQUIRED`. Production launcher `DAY 31/hold-only-recovery/start_hold_only.py` cannot select WEB MANUAL. Starting a second Owner is forbidden.

## Required evidence before any profile change

1. Full FC readback PASS from `FULL-FC-READBACK.md` on this boot.
2. Active Lua hashes equal the three candidate hashes in that file. A local file hash is not that evidence.
3. HOLD-only values: service 0, apply-only 1, CH 999/2000, servo 94/95, `RC_OPTIONS` bit 2 set.
4. Separate operator admission, traction isolation, platform fixation, both brakes physically clamped, and independent STOP in reach. Trusted inhibit remains. STOP remains latched.

## Parameter transition

Use `DAY 41/web_manual_profile_transition.py`. The Lua order is in `WEB-MANUAL-PROFILE-TRANSITION.md`.

HOLD-only to WEB MANUAL writes `UGVB_SERVICE=3`, confirms it, then writes `UGVB_APPLY_ONLY=0` and confirms it. The other five parameters must already match and must stay unchanged. Each confirmation is a new read. A failed write is not retried. An unfinished journal blocks another forward attempt. Recovery is `recover-hold-only`.

The running Lua script does not enter WEB MANUAL merely because those parameters changed. The script selects that branch only at start. This package does not restart Lua. After the parameter window, `LUA_RESTART_REQUIRED` remains a separate admission. Do not treat the parameter PASS as WEB MANUAL activation.

## Launcher

The existing Owner flag is `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`. Accepted Stage B `hold_runner.py` already has that choice. The candidate launcher is `DAY 41/start_web_manual.py`. The candidate drop-in is `DAY 41/zzzz-day41-web-manual.conf`. The manifest is `DAY 41/WEB-MANUAL-INSTALL-MANIFEST.json`. None of these are installed. Installation, `daemon-reload`, and Owner restart need a later admission, and only after the Lua restart gate.

Until that launcher is the running Owner, RELEASE stays `BRAKE_SERVICE_REQUIRED`. Do not bypass that blocker.

## Return to HOLD-only

1. APPLY. Operator confirms both mechanisms physically clamped.
2. Run `to-hold-only` with the same admission flags. It writes `UGVB_APPLY_ONLY=1`, confirms it, then writes `UGVB_SERVICE=0` and confirms it.
3. Lua restart is again required before the script start is APPLY-only. Until that separate admission, the previous WEB MANUAL script stays latched in APPLY if it saw apply-only leave 0.
4. If the WEB MANUAL launcher was installed, roll it back to the saved HOLD-only drop-in. Start the unchanged HOLD-only launcher. Run `check_hold_only.py`.
5. Expected final state: HOLD/DISARMED, one serial owner, PWM 999/999, STOP and inhibit active, movement false, `BRAKE_SERVICE_REQUIRED`, ExternalNav OFF/0, both brakes physically applied.

## Recovery

If the transition fails, do not retry the write. APPLY if the link still works. Use the independent frontal STOP if control is lost. Leave the rover fixed. Keep inhibit. Do not use STOP RESET to resume. Run `recover-hold-only` only under a new admission. It restores apply-only 1 before service 0. If readback cannot be confirmed, leave the journal incomplete and keep RELEASE forbidden. Do not roll back Stage B and do not remove inhibit.

## Why admission stays closed

The full readback has not been run on this boot. Active Lua hashes are unconfirmed. No approved Lua restart has been admitted. The WEB MANUAL launcher is not installed. The parameter window has not been run. Until those are done under separate admissions, WEB MANUAL must not be selected.
