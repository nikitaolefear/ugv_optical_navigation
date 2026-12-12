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

`DAY 41/candidate/ugv_brake.lua` SHA256 `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`

After the selected branch has initialized, the candidate repeats one `STATUSTEXT` at most once per second. Each report includes this Lua state's session token (millis captured once at script load) and the generation time. Neither field alone is session identity.

- `UGVB_PROFILE APPLY_ONLY <session> <millis>`
- `UGVB_PROFILE WEB_MANUAL <session> <millis>`
- `UGVB_PROFILE WEB_MANUAL NOT_READY <session> <millis>` if WEB MANUAL started and the modules did not become ready
- `UGVB_PROFILE SERVICE_<n> <session> <millis>` for the other service branches

The report is sent with `pcall`. A GCS failure does not stop the brake loop. The candidate does not change `set_output_pwm` calls, SERVICE checks, APPLY, RELEASE, or the handoff conditions. It is not deployed.

## Freshness

`DAY 41/active_profile.py` SHA256 `9541c8edc30fcd61b4848e1edeaafa9081478df750a1db060f510c4217ff94ef` opens a new exclusive window after journal phase `lua_restart_confirmed`. Evidence I/O happens first. The serial input is then flushed and the MAVLink parser is reset immediately before the observation window. A profile text confirms the branch only when all of these are true:

- The Lua restart window stored `restart_before_boot_ms` from `SYSTEM_TIME.time_boot_ms` sampled before `MAV_CMD_SCRIPTING`. Missing floor stays BLOCKED.
- The text arrived after the window opened.
- The text carries this Lua state's session token. Legacy `UGVB_PROFILE <branch> <millis>` texts have no token and do not confirm.
- The observation session is that integer token. The string `current` is not an identity.
- The session token is strictly greater than `restart_before_boot_ms`. An old Lua session that keeps sending fresh messages after `COMMAND_ACK` still has its original load token and stays stale.
- Generation `millis` is clock-correlated with `SYSTEM_TIME.time_boot_ms` from FC `1/1` within 2 seconds, and is not before the session token.
- `millis` correlation, APPLY PWM `999/999`, and parameter match are not session identity by themselves.
- The decision is no more than 2 seconds after that receipt.
- `restart_confirmed` is not hardcoded. `COMMAND_ACK` is ignored.
- The branch matches the requested profile.
- WEB MANUAL is ready.
- No `Lua:` error was received.

A text from the previous Lua session, a text whose session token is not after the pre-restart clock, a text received before the window, a text older than 2 seconds, a text without a session token, or a text whose generation time does not match the FC clock is stale. Stale evidence does not confirm the new profile. Parameter match, file hash, PWM, clock correlation, and `COMMAND_ACK` do not confirm a new Lua session. The candidate hash is a prerequisite for trusting the report. It is not the report.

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
