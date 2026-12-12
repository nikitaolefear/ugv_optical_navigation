# DAY 41 — LUA DIRECTORY COMPLETENESS RESOLUTION

Offline only. No SSH, no Pi, no FC, no exclusive window, no MAVFTP write, no PARAM_SET, no Lua deployment, no firmware change, no service restart, no ARM, no movement, no RELEASE, no safety bypass, no main merge.

Branch: `feature/ugv-day41-lua-directory-completeness` from accepted parser `bb701521a7c4989c50b54909b98efa3a0cb54a08`.

Independent acceptance `eef1e736ce7c092831bb8474301e1b7eadfb0ec2` was not edited. The MAVFTP directory parser was not rewritten.

Firmware: Rover-4.7.2 commit `fb773567896014da007bca58358704d4a0d8516f`.

## Firmware Lua loading

`lua_scripts::run_engine` calls `load_all_scripts_in_dir(L, SCRIPTING_DIRECTORY)` when `SCR_DIR_DISABLE` bit 1 is clear. On FatFs, `SCRIPTING_DIRECTORY` is `/APM/scripts`.

`load_all_scripts_in_dir` (`lua_scripts.cpp`):

- `readdir` of that directory only. No recursion into `modules/`.
- Skip `d_name` with `uint8_t` length &lt; 5.
- Skip names starting with `.`.
- Skip names whose last four bytes are not exactly `.lua`.
- `luaL_loadfile` on `/APM/scripts/<d_name>`. No `d_type` check.

If `HAL_HAVE_AP_ROMFS_EMBEDDED_LUA` is compiled in and ROMFS is not disabled, `@ROMFS/scripts` is also autoloaded. Stock Rover 4.7.2 does not expose that set over MAVFTP. This window does not claim ROMFS is empty.

Modules are not autoloaded. `lua_get_modules_path()` sets `package.path` to `@ROMFS/scripts/modules/?.lua` and `/APM/scripts/modules/?.lua`. Extra modules run only if `require()` finds them.

## MAVFTP omitted-entry conditions

`GCS_FTP.cpp` `gen_dir_entry` / `list_dir`:

- FatFs `readdir` sets `d_type` to `DT_REG` or `DT_DIR`. Ordinary files are not dropped for type.
- `stat` failure returns -1: omitted and not counted in offset.
- Packed file record is `F` + name + TAB + decimal size + NUL. `needed_space > 239` is omitted and not counted.
- Packing uses `(required_space + index) >= 239` then `break`. At index 0, `needed_space >= 239` yields an empty page and EOF. That name never appears.
- Remaining-space `&lt; 3` during packing returns -1 and `continue`. Those names are still serializable on a later offset because the offset burn uses a full 239-byte buffer. Correct pagination therefore recovers them. The accepted parser already counts serialized records, including `D.` / `D..`.

Unserializable-forever Lua names are therefore the long ones: `d_name` length 226–255 with a large size, or 235–255 even at size 0. `MAX_NAME_LEN` is 255.

## Can omitted entries execute?

Yes. Autoload does not use `gen_dir_entry`. A `/APM/scripts/*.lua` name that MAVFTP omits is still passed to `luaL_loadfile`.

A listed extra `.lua` still fails closed. Absence of extra names in a listing is not proof that omitted autoload names are absent.

## Complete executable inventory

Not provable from MAVFTP ListDirectory on Rover 4.7.2.

`SCR_LD_CHECKSUM` / `SCR_RUN_CHECKSUM` are required-value parameters. The live XOR is written to them only if `SCR_DEBUG_OPTS` bit 5 is set (a parameter write). That is not a read-only inventory. STATUSTEXT runtime names require debug bits and are not a complete set.

There is no safe software MAVFTP or PARAM_REQUEST_READ method that lists every autoload name.

## Four evidence classes (do not merge)

| Evidence | What it proves | Live MAVFTP |
|---|---|---|
| Known three Lua identity | SHA256 of the three listed WEB MANUAL files | Possible after listing those names |
| Listed directory inventory | Names MAVFTP actually returned | Possible. Extra listed `.lua` fails closed |
| Complete executable Lua inventory | Every autoload `.lua` in `/APM/scripts` | UNPROVABLE via MAVFTP |
| Active runtime profile | `UGVB_PROFILE` session after restart | Separate window. Not a directory listing |

`FULL_FC_READBACK_PASS` is listed identity plus parameters, firmware, Owner restore. The journal also prints `EXECUTABLE_LUA_INVENTORY_UNPROVABLE` and `LISTED_LUA_IDENTITY_PASS`. Those are not one PASS.

## Recommended verification method

Keep the accepted MAVFTP parser. Use it only for listed inventory and the three-file hashes.

Prove complete executable inventory with a controlled offline read of the SD card. Do not run that procedure from this task.

## Operator SD inventory runbook (not executed)

Do not start this procedure without a separate written admission. Required flags, all explicit:

- `sd-lua-inventory-admitted`
- `owner-down-admitted`
- `traction-isolated`
- `platform-fixed`
- `independent-stop-reachable`
- `brakes-physically-clamped`

Preconditions: HOLD/DISARMED already confirmed on this boot, both mechanical brakes applied, C/D isolated, trusted inhibit present, independent STOP in reach, Owner not holding the serial port.

Steps:

1. Confirm HOLD/DISARMED from an already-admitted read-only path. Do not ARM. Do not PARAM_SET. Do not MAVFTP write.
2. Stop Owner with the existing exclusive-window restore path if it is running. Leave brakes applied.
3. Power the FC down so FatFs is unmounted. Do not pull the SD card from a live Pixhawk.
4. Remove the SD card. Do not leave the vehicle able to arm. Keep STOP in reach.
5. On a trusted offline Windows or Linux reader, mount the volume read-only. Do not write to the card.
6. Inventory `APM/scripts` (non-recursive) and `APM/scripts/modules` (non-recursive). Record every directory entry name, size, and SHA256. Include names that MAVFTP would omit (length 226–255, non-ASCII, etc.).
7. PASS only if:
   - `APM/scripts` contains exactly `ugv_brake.lua` as a `.lua` autoload name (not starting with `.`, length ≥ 5, suffix `.lua`).
   - No other autoload `.lua` exists in `APM/scripts`.
   - `APM/scripts/modules` contains exactly `rc_arbiter.lua` and `web_manual_command.lua` as `.lua` files, and no extra `.lua`.
   - The three SHA256 values match the WEB MANUAL candidates.
8. FAIL closed on any extra autoload `.lua`, any extra module `.lua`, hash mismatch, unreadable card, or write to the card.
9. Remount is not a substitute for later MAVFTP listed identity. After reinserting the card and powering the FC, a separate admitted listed-identity readback is still required.
10. Hidden names starting with `.` are not autoloaded. Still record them. They are not a listed-inventory PASS.

This procedure does not change firmware, Lua, parameters, or brake logic.

## Code

Accepted parser functions in `full_fc_readback.py` are unchanged in behaviour. The file now imports `lua_directory_completeness.py` and prints the four evidence classes. `require_brake_files()` still rejects extra listed Lua. Current `full_fc_readback.py` SHA256 `b59cc0c389c2068c615611d55b7203b7ae4046a12f09bfe658fc98052fc7ab85`. Accepted parser SHA256 remains `00c68b7178c31d82489f16e417bf23f7b2d8871fe31e29398cb15ac5ec3bb42a`.

## Tests

`test_lua_directory_completeness.py` covers autoload rules, long-name omit, listed extra Lua still fail-closed, and the ban on merging listed identity into executable completeness.

No serial port was opened.
