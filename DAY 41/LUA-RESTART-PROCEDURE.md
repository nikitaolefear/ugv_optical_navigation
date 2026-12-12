# DAY 41 — LUA RESTART PROCEDURE

Offline procedure. No Pixhawk command was sent. No FC reboot was requested.

## Supported mechanism

ArduPilot Rover 4.7.2 can restart Lua scripting without rebooting the Pixhawk.

The supported command is `MAV_CMD_SCRIPTING` `42701`, sent as `COMMAND_LONG` or `COMMAND_INT`, with `param1 = 3` (`SCRIPTING_CMD_STOP_AND_RESTART`). Rover converts `COMMAND_LONG` to `COMMAND_INT` and passes the packet to `AP_Scripting::handle_command_int_packet`. That handler sets `_restart` and `_stop`. The scripting thread then leaves `lua_scripts::run`, prints `Scripting: stopped`, waits, and starts a new Lua state. After the new engine starts it prints `Scripting: restarted`.

Sources for that exact release:

- [AP_Scripting.cpp](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/AP_Scripting/AP_Scripting.cpp)
- [GCS_Common.cpp](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/GCS_MAVLink/GCS_Common.cpp)
- [lua_scripts.cpp](https://raw.githubusercontent.com/ArduPilot/ardupilot/Rover-4.7.2/libraries/AP_Scripting/lua_scripts.cpp)

`SCR_ENABLE` is marked reboot-required for the initial enable. If scripting was enabled at boot, setting `SCR_ENABLE` to 0 and back to 1 can also restart the engine. This procedure does not use that path, because it writes a parameter and is unnecessary when the MAVLink command is accepted.

RC auxiliary function `STOP_RESTART_SCRIPTING` can call the same restart. This procedure does not use RC. WEB MANUAL does not take RELEASE authority from CH8.

A Pixhawk reboot also reloads scripts. This procedure does not reboot the FC. A reboot leaves the accepted HOLD window and is a separate safety event.

## Firmware compatibility

The command exists in the Rover 4.7.2 source. Historical vehicle reports recorded Rover 4.7.2 and `SCR_ENABLE=1`. This boot has not freshly confirmed `AUTOPILOT_VERSION`. The restart tool refuses unless the version read in the admitted window is 4.7.2 and `SCR_ENABLE` is 1. If the command is denied or unsupported, the window stops. Scripting is not restarted by another method.

## Side effects

The command restarts every Lua script, not only `ugv_brake.lua`. During the stop:

- Loaded scripts stop running. `ugv_brake.lua` stops refreshing brake PWM.
- The scripting thread waits about 1 second before it starts the engine again.
- MAVLink receive state owned by scripts is discarded with the old Lua state.
- Script serial buffers, I2C devices, PWM sources, sockets, and the script command-block list are cleared.
- Auxiliary arming authorizations are reset when that feature is compiled in.
- A heap allocation failure prints `Scripting: Unable to allocate memory` and leaves scripting stopped.
- A load or runtime error removes that script and can leave a `Lua:` status text. A later arming check can fail. This procedure does not ARM.

## Output safety

`ugv_brake.lua` drives the brakes with `SRV_Channels:set_output_pwm(94, ...)` and `set_output_pwm(95, ...)`. In Rover 4.7.2 that call sets `have_pwm_mask`. `calc_pwm` then leaves that channel at the last PWM. When the script stops, the last PWM stays on the output. It is not replaced by trim.

That hold is safe only when the last command was APPLY `999` on both outputs. The procedure therefore requires:

1. Traction C/D isolated, rover fixed, both brakes physically clamped, independent STOP in reach, trusted inhibit present.
2. Separate operator admission.
3. HOLD/DISARMED, Owner stopped, one serial owner.
4. Fresh PWM `999/999` before the command. If `SERVO_OUTPUT_RAW` is not received, the window stops.
5. Fresh PWM `999/999` after the restart.
6. Operator confirmation that both mechanisms stayed clamped. PWM is not mechanical proof.

If the last PWM is not `999/999`, the restart stays blocked. The procedure does not RELEASE, ARM, or remove inhibit.

## Parameter write is not profile activation

`ugv_brake.lua` selects APPLY-only or WEB MANUAL only when the script starts. Writing `UGVB_SERVICE` and `UGVB_APPLY_ONLY` changes the values the next start will read. It does not move the running script into `web_manual_update`.

After a restart, readiness of the three files is checked by reading them again from the FC and matching the candidate SHA256 values. A missing file, a hash mismatch, a `Lua:` error, or a missing `Scripting: restarted` text fails the window. The tool sends the restart command once. It does not retry.

## Active profile verification

The APPLY-only branch can emit `UGVB_HOLD_RX APPLY_ONLY` after it receives a fresh `UGVBRAKE03` HOLD. The WEB MANUAL branch does not emit that text and does not emit a branch name at start.

The exclusive restart window has no Owner HOLD sender. The accepted post-restore observer does not collect `STATUSTEXT`. Therefore this package can confirm that scripting restarted. It cannot confirm which `ugv_brake.lua` branch is running. After a successful engine restart the tool prints `ACTIVE_PROFILE_UNCONFIRMED`. WEB MANUAL activation stays closed.

A later admitted observation can use this rule, and only with a fresh receipt:

- HOLD-only branch: `UGVB_HOLD_RX APPLY_ONLY` after HOLD-only Owner HOLD.
- WEB MANUAL branch: restart confirmed, files and parameters match, PWM remains `999/999`, and `UGVB_HOLD_RX` does not appear while HOLD-only Owner is sending HOLD. Absence alone is not enough if the earlier APPLY-only receipt was never observed on this boot.

Until that observation exists, the active profile stays unconfirmed.

## Recovery

If the restart fails, do not send the command again. Keep the rover fixed, keep inhibit, and keep RELEASE forbidden. If scripting stayed stopped, the outputs hold the last PWM. Confirm both brakes physically. Restore the HOLD-only Owner with the existing restore path. Return the two parameters with `recover-hold-only` under a separate admission. A HOLD-only Lua restart is another admitted window, and only after the parameters are HOLD-only and PWM is `999/999`. Do not reboot the FC to recover this window. Do not remove inhibit.

## Executable

`DAY 41/lua_restart.py` uses the existing exclusive window. It does not write parameters. It requires journal phase `parameters_confirmed` for WEB MANUAL, or `hold_only_confirmed` for the HOLD-only return. Admission flags: `--lua-restart-admitted`, `--owner-down-admitted`, `--traction-isolated`, `--platform-fixed`, `--independent-stop-reachable`, `--brakes-physically-clamped`.

This window was not opened.
