# DAY 41 — ACTIVE LUA PROFILE VERIFICATION

Offline preparation. No Pixhawk command was sent. No Lua file was deployed.

## Existing telemetry

The accepted `ugv_brake.lua` selects its branch only when the script starts.

- `UGVB_APPLY_ONLY=1` starts the APPLY-only loop. That loop can emit `UGVB_HOLD_RX APPLY_ONLY` after a fresh `UGVBRAKE03` HOLD.
- `UGVB_APPLY_ONLY=0` and `UGVB_SERVICE=3` start `web_manual_update`. That branch emits no startup text and no branch name.
- `rc_arbiter.lua` and `web_manual_command.lua` emit no status text.

These read-only facts do not identify the running branch:

- The seven parameters are the values the next start will read. A running script keeps the branch it already selected.
- MAVFTP SHA256 identifies the files on the FC. It does not say which branch that file selected.
- `COMMAND_ACK` for `MAV_CMD_SCRIPTING` and the texts `Scripting: stopped` / `Scripting: restarted` confirm the engine restart. They do not name the branch.
- `SERVO_OUTPUT_RAW` `999/999` is the same while both branches stay in APPLY.
- Rover 4.7.2 `SCR_LD_CHECKSUM` and `SCR_RUN_CHECKSUM` are file CRC checks used by arming. They do not name a branch. Saving those checksums writes parameters. This procedure does not write them.
- `SCR_DEBUG_OPTS` can print `Lua: Running` with a file name. That name is not the branch inside `ugv_brake.lua`.

`UGVB_HOLD_RX APPLY_ONLY` can identify the APPLY-only branch when that receipt is fresh and the HOLD-only Owner is sending `UGVBRAKE03`. The same receipt is absent when APPLY-only has no valid `UGVB_LINK`, when the receiver did not start, when no HOLD arrived, or when `STATUSTEXT` was not collected. WEB MANUAL is also silent. Absence of `UGVB_HOLD_RX` is not proof of WEB MANUAL.

Rover 4.7.2 sources used for this check:

- [lua_scripts.cpp](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/AP_Scripting/lua_scripts.cpp)
- [AP_Scripting.cpp](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/AP_Scripting/AP_Scripting.cpp)
- [bindings.desc](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/AP_Scripting/generator/description/bindings.desc)

`gcs:send_text` is available to Lua. The accepted scripts do not use it to report the selected branch.

Existing telemetry is not sufficient.

## Candidate

The accepted file is unchanged:

`DAY 31/patches/web-manual-service/payload/pixhawk/ugv_brake.lua` SHA256 `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7`

The candidate is a separate file for independent acceptance:

`DAY 41/candidate/ugv_brake.lua` SHA256 `9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9`

After the selected branch has initialized, the candidate repeats one `STATUSTEXT` at most once per second:

- `UGVB_PROFILE APPLY_ONLY <millis>`
- `UGVB_PROFILE WEB_MANUAL <millis>`
- `UGVB_PROFILE WEB_MANUAL NOT_READY <millis>` if WEB MANUAL started and the modules did not become ready
- `UGVB_PROFILE SERVICE_<n> <millis>` for the other service branches

The report is sent with `pcall`. A GCS failure does not stop the brake loop. The candidate does not change `set_output_pwm` calls, SERVICE checks, APPLY, RELEASE, or the handoff conditions. It is not deployed.

## Freshness

`DAY 41/active_profile.py` opens a new exclusive window after journal phase `lua_restart_confirmed`. The serial input is flushed before the window. A profile text confirms the branch only when all of these are true:

- The text arrived after the window opened.
- The text belongs to this observation session.
- The decision is no more than 2 seconds after that receipt.
- The branch matches the requested profile.
- WEB MANUAL is ready.
- No `Lua:` error was received.

A text from the previous Lua session, a text received before the window, or a text older than 2 seconds is stale. Stale evidence does not confirm the new profile. Parameter match, file hash, and `COMMAND_ACK` do not confirm the branch. The candidate hash is a prerequisite for trusting the report. It is not the report.

## Fail-closed

If the fresh confirmation is missing, the tool prints `ACTIVE_PROFILE_UNCONFIRMED`. RELEASE stays blocked. Movement stays false. Trusted inhibit stays active. The observation is not retried. The journal phase becomes `active_profile_unconfirmed`.

A confirmed branch still does not permit RELEASE. Launcher installation remains a later admission.

## Recovery

A failed observation does not restart Lua and does not write parameters. Keep the rover fixed, keep STOP, and keep inhibit. Restore the HOLD-only Owner with the existing restore path. `recover-hold-only` remains a separate admission. After HOLD-only parameters and a HOLD-only Lua restart, the same observation confirms APPLY-only only from a fresh `UGVB_PROFILE APPLY_ONLY` text.

## Offline tests

```text
python -m unittest test_full_fc_readback.py test_web_manual_profile_transition.py test_lua_restart.py test_active_profile.py
```

The previous 32 tests remain. The new checks cover the correct HOLD-only profile, the correct WEB MANUAL profile, missing evidence, stale evidence, an incorrect profile, restart timeout, Lua initialization failure, and recovery to HOLD-only. No serial port is opened.
