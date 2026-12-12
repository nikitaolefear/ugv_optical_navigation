# DAY 41 — WEB MANUAL ACTIVATION RUNBOOK

**READY FOR WEB MANUAL ADMISSION — NO.** This runbook is the transition order. It was not executed. `BRAKE_SERVICE_REQUIRED` stays in force until the service is actually selected and the profile matches.

## Current state

HOLD-only Owner, `--brake-hold-only`, `--externalnav-observe-only`, no `--isolated-brake-cycle`. RELEASE returns `BRAKE_SERVICE_REQUIRED`. Production launcher `DAY 31/hold-only-recovery/start_hold_only.py` cannot select WEB MANUAL. Starting a second Owner is forbidden.

## Required evidence before any profile change

1. Full FC readback PASS from `FULL-FC-READBACK.md` on this boot.
2. Active Lua hashes equal the three candidate hashes in that file. A local file hash is not that evidence.
3. HOLD-only values: service 0, apply-only 1, CH 999/2000, servo 94/95, `RC_OPTIONS` bit 2 set.
4. Separate operator admission for the service window. Trusted inhibit remains. STOP remains latched. C/D stay isolated. VESC limit stays ±2%.

## Transition HOLD-only → VESC_ISOLATED_WEB_MANUAL

The existing Owner flag is `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`. It also requires `--brake-hold-only`, the current `--functional-brake-boot-id`, trusted inhibit, HOLD/DISARMED, committed STOP, fresh GPIO17, and no open diagnostic cycle. WEB MANUAL does not use CH8 as the RELEASE condition.

The production launcher does not pass that flag. The minimum offline candidate is `DAY 41/start_web_manual.py` SHA256 `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9`. It keeps the HOLD-only command and adds only that selector. It is not installed. Installing it, changing the drop-in, or restarting Owner needs a later admission.

No approved parameter-write tool is in this baseline. The future write, when separately admitted, is only `UGVB_SERVICE=3` and `UGVB_APPLY_ONLY=0`, after the HOLD-only readback, with the other five values already matching. This task does not write them.

Order after those admissions:

1. Confirm the full readback PASS and the physical prerequisites.
2. Stop HMI, gateway and Owner in the admitted window. Do not open a second serial owner.
3. Apply the admitted profile write. Read the seven parameters back. WEB MANUAL values must match before Owner starts.
4. Start the candidate launcher only after it has been installed by that later admission. Confirm argv contains `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL` and the current boot id.
5. Confirm `BENCH_READY`, a fresh HOLD lease, and that RELEASE is no longer blocked by `BRAKE_SERVICE_REQUIRED`. If the blocker remains, stop. Do not bypass it.
6. Operator permission for APPLY/RELEASE is `pixhawk.brakes`. RELEASE also requires `confirmed: true` and a fresh `request_id`.

## Return to HOLD-only

1. APPLY from the tablet. Operator confirms both mechanisms physically clamped.
2. Stop the WEB MANUAL Owner. Restore `UGVB_APPLY_ONLY=1` and `UGVB_SERVICE=0` only under the same separate write admission, then read them back.
3. Start the unchanged HOLD-only launcher. Run `check_hold_only.py`.
4. Expected final state: HOLD/DISARMED, one serial owner, PWM 999/999, STOP and inhibit active, movement false, `BRAKE_SERVICE_REQUIRED`, ExternalNav OFF/0, both brakes physically applied.

## Recovery

If the transition fails, APPLY if the link still works, use the independent frontal STOP if control is lost, leave the rover fixed, keep inhibit, and do not use STOP RESET to resume. Restore HOLD-only only by the procedure above. Do not roll back Stage B and do not remove inhibit.

## Why admission stays closed

The full readback has not been run on this boot. Active Lua hashes are unconfirmed. The WEB MANUAL launcher is not installed. The parameter write has no approved executable. Until those are done under separate admissions, WEB MANUAL must not be selected.
