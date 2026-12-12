# DAY 41 — WEB MANUAL FINAL PACKAGE

Offline package for independent acceptance. Live activation is not included.

## Components

| Step | Artifact | State |
|---|---|---|
| Full FC readback | `full_fc_readback.py`, `FULL-FC-READBACK.md` | Prepared, not run |
| Active Lua file verification | Same readback window, MAVFTP read of the three files | Prepared, not run |
| Profile transition | `web_manual_profile_transition.py`, `WEB-MANUAL-PROFILE-TRANSITION.md` | Prepared, not run |
| Lua restart | `lua_restart.py`, `LUA-RESTART-PROCEDURE.md` | Prepared, not run |
| Active branch confirmation | `active_profile.py`, `candidate/ugv_brake.lua`, `ACTIVE-LUA-PROFILE-VERIFICATION.md` | Candidate prepared, not deployed |
| WEB MANUAL launcher | `start_web_manual.py`, `zzzz-day41-web-manual.conf` | Prepared, not installed |
| Installation manifest | `WEB-MANUAL-INSTALL-MANIFEST.json` | Not applied |
| Physical brake card | `PHYSICAL-BRAKE-OPERATOR-CARD.md` | Not run |
| HOLD-only recovery | `recover-hold-only`, HOLD-only launcher rollback, `check_hold_only.py` | Prepared, not run |

Accepted components were not changed: full readback, profile transition, `start_web_manual.py`, and the accepted `ugv_brake.lua`. The observability candidate is a separate file.

## Prerequisites

All of these are required before the first live window of this package:

- Separate operator admission for that window only.
- Rover fixed, VESC C and D disconnected, both brakes physically clamped, independent STOP in reach.
- Trusted inhibit present. STOP latched. HOLD/DISARMED.
- One serial owner. No second Owner.
- `BRAKE_SERVICE_REQUIRED` remains until the WEB MANUAL Owner is actually running. It is not bypassed.

## Execution order

Each step is a separate admission. A later step does not start because an earlier document exists.

1. Full FC readback and active Lua verification. PASS requires the seven parameters, FTP capability, and matching hashes from the FC.
2. Profile transition to WEB MANUAL parameters. PASS is parameter readback only. The running Lua branch is unchanged.
3. Lua restart. PASS requires Rover 4.7.2, `SCR_ENABLE=1`, matching files, PWM `999/999` before and after, `COMMAND_ACK` accepted, `Scripting: stopped`, and `Scripting: restarted`. The tool then prints `ACTIVE_PROFILE_UNCONFIRMED`.
4. Active branch confirmation from `ACTIVE-LUA-PROFILE-VERIFICATION.md`. This step requires the accepted candidate on the FC and a fresh `UGVB_PROFILE` text. Parameter match, file hash, and `COMMAND_ACK` do not confirm the branch. Until that fresh text exists, print `ACTIVE_PROFILE_UNCONFIRMED` and stop. Do not install the launcher and do not start WEB MANUAL on an unconfirmed branch. The candidate is not deployed by this package.
5. Launcher installation, only after the branch is confirmed and under its own admission. Manifest and rollback are in the profile-transition runbook.
6. WEB MANUAL Owner start, only after installation. If RELEASE still returns `BRAKE_SERVICE_REQUIRED`, stop.
7. Physical brake operator card, only after WEB MANUAL admission.
8. HOLD-only recovery: APPLY, physical clamp, `to-hold-only`, Lua restart back to APPLY-only, fresh `UGVB_PROFILE APPLY_ONLY`, launcher rollback, `check_hold_only.py`. Expected end state includes `BRAKE_SERVICE_REQUIRED`.

## Recovery

A failed step is not retried automatically. Keep fixation, isolation, STOP, and inhibit. Restore the HOLD-only Owner with the existing restore path. Use `recover-hold-only` only under a new admission. Do not reboot the FC as the recovery for this package. Do not remove inhibit.

## Offline tests

Run from `DAY 41`:

```text
python -m unittest test_full_fc_readback.py test_web_manual_profile_transition.py test_lua_restart.py test_active_profile.py
```

43 tests, PASS. The previous 32 tests remain. No serial port is opened.

## Decision

Independent offline acceptance can review this package, including the observability candidate. Live activation stays closed while the full readback, candidate deployment, Lua restart, fresh branch confirmation, and launcher installation are unrun, and while `BRAKE_SERVICE_REQUIRED` remains.
