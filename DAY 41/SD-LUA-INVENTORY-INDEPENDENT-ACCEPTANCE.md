# ЗВІТ CURSOR №1 | DAY41 — SD LUA INVENTORY ACCEPTANCE

Дата: 12.12.2026. Незалежний агент приймання альтернативного методу повного Lua inventory. Candidate files не змінювалися. Live Pi/FC/SSH/Owner stop/SD removal/FC power cycle/PARAM_SET/Lua deployment/firmware/ARM/рух/RELEASE/safety bypass/main merge не виконувалися. Фізична SD-процедура лише підготовлена.

## 0. Baseline

| Item | Expected | Observed |
|---|---|---|
| Candidate | `e01561e3c77fb4b99977661b43f8eb65b473c9bc` | worktree HEAD `e01561e3c77fb4b99977661b43f8eb65b473c9bc` |
| Source branch | `feature/ugv-day41-lua-directory-completeness` | local and `origin` both `e01561e` |
| Current branch | `feature/ugv-day41-sd-inventory-independent-acceptance` | created from the exact candidate SHA |
| Worktree | `C:\Users\user\UGV-Day30\day41-sd-inventory-independent-acceptance` | candidate files unchanged |
| Previous independent MAVFTP acceptance | `eef1e736ce7c092831bb8474301e1b7eadfb0ec2` | `origin` matches; that branch was not edited |
| `full_fc_readback.py` SHA256 | `b59cc0c389c2068c615611d55b7203b7ae4046a12f09bfe658fc98052fc7ab85` | independent hash matches |
| Package SHA256 | `b5378fc3201e0a98680ed5258ba9b412eb7bc94e857d73556be6ea95d2230515` | SHA256 of `DAY 41/SHA256SUMS` matches |
| Developer tests | 107/107 PASS | independently rerun 107/107 PASS |
| Developer report | `DAY 41/LUA-DIRECTORY-COMPLETENESS-RESOLUTION.md` | present; SHA256 `1af97829e21aad6c7b7d33aa1f287df5825afee174a64a1f0bf7388bca40142a` |

Candidate source worktree `C:\Users\user\UGV-Day30\day41-web-manual-independent` remains at `e01561e` and was not edited.

## 1. Candidate integrity — PASS

`DAY 41/SHA256SUMS` has 28 entries. Independent SHA256 of every listed file matched. Zero mismatch, zero missing.

Pinned exclusive-window dependency `DAY 39/readback/exclusive_readback.py` remains `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888`.

Exact diff from accepted parser candidate `bb701521a7c4989c50b54909b98efa3a0cb54a08` is 8 files, +406/−12:

- `DAY 41/FULL-FC-READBACK.md`
- `DAY 41/LUA-DIRECTORY-COMPLETENESS-RESOLUTION.md`
- `DAY 41/SHA256SUMS`
- `DAY 41/WEB-MANUAL-INSTALL-MANIFEST.json`
- `DAY 41/full_fc_readback.py`
- `DAY 41/lua_directory_completeness.py`
- `DAY 41/test_lua_directory_completeness.py`
- `DAY 41/web_manual_profile_transition.py`

`full_fc_readback.py` ListDirectory behaviour is unchanged. The revision imports `lua_directory_completeness.py` and prints split evidence: `LISTED_LUA_IDENTITY_PASS` and `EXECUTABLE_LUA_INVENTORY_UNPROVABLE`. Manifest field `complete_executable_lua_inventory` is `UNPROVABLE`. `candidate/ugv_brake.lua` remains the observability candidate `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`, not the accepted live hash.

## 2. MAVFTP limitation confirmed — PASS

Independent firmware source: ArduPilot tag `Rover-4.7.2`, commit `fb773567896014da007bca58358704d4a0d8516f`. Official Pixhawk6C listing `git-version.txt` matches that commit. `features.txt` shows `AP_SCRIPTING_ENABLED` and `AP_MAVLINK_FTP_ENABLED`.

`lua_scripts::load_all_scripts_in_dir` scans `/APM/scripts` only. It skips length &lt; 5, names starting with `.`, and names whose last four bytes are not exactly `.lua`. It then calls `luaL_loadfile`. There is no `d_type` check. Autoload does not use MAVFTP packing.

`GCS_FTP.cpp` `gen_dir_entry` / `list_dir` omit a file when `stat` fails or packed `needed_space` cannot fit in 239 bytes. Independent packing math:

- `needed_space = 1 + name + 1 + decimal_digits(size) + 1`
- length 226 with size `0xFFFFFFFF` needs 239 and is omitted
- length 235 with size 0 needs 239 and is omitted
- length 255 is unlistable

Those omitted names still autoload. A listed extra `.lua` still fails closed. Absence of extra names in a MAVFTP listing is not proof that omitted autoload names are absent. Complete executable Lua inventory remains UNPROVABLE through MAVFTP. Further MAVFTP parser cycles cannot close that gap.

`lua_get_modules_path()` searches `@ROMFS/scripts/modules/?.lua` and `/APM/scripts/modules/?.lua`. ROMFS takes priority when both directories are enabled. Modules are not autoloaded. `ugv_brake.lua` does `require("rc_arbiter")` and `require("web_manual_command")`. Nested `require` paths can load extra module `.lua` files, including `?/init.lua`.

ROMFS residual: stock Pixhawk6C hwdef in Rover-4.7.2 has no `ROMFS` directory (GitHub tree 404). Official firmware enables `AP_FILESYSTEM_ROMFS_ENABLED`. Embedded Lua autoload occurs only if the live image contains `scripts/*.lua` (`HAL_HAVE_AP_ROMFS_EMBEDDED_LUA`). The live firmware image was not read in this offline task. SD inventory closes the SD-card catalog. It does not by itself prove ROMFS empty. That residual is outside MAVFTP and outside the SD card.

## 3. SD inventory method — PASS as the completeness method

The developer recommendation is accepted: keep MAVFTP for listed identity and the three hashes; prove the SD-card autoload set by a controlled offline read of the card.

Developer runbook step 5 said to mount the volume read-only and did not require hardware write protection. That step is insufficient on Windows. This acceptance replaces it with the operator runbook and PowerShell script below.

PASS on the card requires:

- `APM/scripts` autoload `.lua` set is exactly `ugv_brake.lua`
- `APM/scripts/modules` `.lua` set is exactly `rc_arbiter.lua` and `web_manual_command.lua`, including nested module `.lua`
- the three SHA256 values and sizes match the accepted baseline
- hidden names and long names are recorded
- any extra autoload `.lua`, extra module `.lua`, hash mismatch, unreadable card, or write to the card fails closed

Hidden names starting with `.` are recorded and are not autoloaded. Nested `.lua` under `APM/scripts` outside `modules/` is recorded; firmware does not recurse autoload into those directories.

Live SD inventory was not run. Method acceptance is not a live card PASS.

## 4. Read-only protection

Ordinary Windows SD attach is writable. Windows can create `System Volume Information`, indexes, and repair writes. The SD LOCK switch is often ignored by USB readers. A software read-only disk flag is not accepted as the protection method.

Required before inventory:

1. Hardware USB write-blocker, or a reader whose write-protect Windows actually reports as read-only.
2. `Get-Disk` shows `IsReadOnly = True` before the script runs.
3. Refuse format, scan-and-fix, and `chkdsk /f`.
4. If `IsReadOnly` is `False`, stop. Do not inventory.

The PowerShell script refuses a live drive unless `Get-Disk.IsReadOnly` is true. `-AllowDirectoryFixture` exists only for offline folder tests and is forbidden on a live card.

## 5. PowerShell inventory script

`DAY 41/sd_lua_inventory.ps1` SHA256 `05f4ebdb51352e66d7614d6f571b54497d46ea8f37c4e8686bc6ecf49da9500e`.

The script:

- opens SD files with `FileAccess.Read` and `FileShare.Read`
- uses `\\?\` paths so long names remain readable
- inventories `APM\scripts` non-recursively and `APM\scripts\modules` recursively
- records every name, size, SHA256, hidden attribute, dot-hidden name, long name (≥ 226), and MAVFTP-unlistable flag
- writes `inventory.json`, `verdict.txt`, and `SHA256SUMS` only under the Windows output directory
- refuses an output path inside the SD root
- does not call disk-mode, format, copy, rename, delete, or attribute commands against the card

Independent fixture runs left the fixture tree hashes and mtimes unchanged.

## 6. Expected Lua hashes — MATCH accepted baseline

Independent hashes of repository baseline files:

| File | Bytes | SHA256 |
|---|---|---|
| `DAY 31/patches/web-manual-service/payload/pixhawk/ugv_brake.lua` | 14370 | `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7` |
| `DAY 31/rc_arbiter.lua` | 2308 | `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946` |
| `DAY 31/patches/web-manual-service/payload/pixhawk/web_manual_command.lua` | 892 | `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d` |

These match `full_fc_readback.py` `FILES` pins. Live card hashes remain UNCONFIRMED until the operator procedure is admitted and run.

## 7. Complete executable inventory verification

SD-card method: accepted, live run UNRUN.

MAVFTP complete executable inventory: UNPROVABLE, confirmed.

Listed identity after reinsert remains a separate admitted readback. Active runtime profile remains a separate window.

ROMFS embedded Lua: UNCONFIRMED on the live image. Stock hwdef evidence makes embedded Lua unlikely, not proven absent.

## 8. FC power-down requirements

Pixhawk 6C can remain powered from USB after main power is removed. Safe card removal requires:

- HOLD/DISARMED already confirmed
- controlled Owner stop through the existing exclusive-window path
- main power off
- USB disconnected
- any other Pixhawk source off
- LEDs off and no USB Pixhawk device
- card removed only from the unpowered FC

This task did not stop Owner, power down the FC, or remove the card.

## 9. Post-boot acceptance requirements

FC power cycle ends the current boot. Previous PASS results do not transfer:

| Previous acceptance | Result | Evidence SHA256 | Boot |
|---|---|---|---|
| 5MIN USB | 212/212 PASS | `15d60c33a0ad49836912a717909e9fa0c51c7ed477bd8083072e7165ce052b52` | `bb644826-93ac-4107-9403-bb0d58db7583` |
| 35MIN HOLD retry | 1051/1051, 2100.230 s, max gap 2.239 s PASS | `c7e4ed7e188f61a96f755e53dae6893a2fe75c493e30d1d26c446b9abaa91b2d` | same boot |

DAY 31 USB diagnostics and DAY 41 restore notes already state that a snapshot before power-down does not carry over. After the card is returned and the FC is powered:

1. Restore Owner through the existing restore path. Confirm one serial owner, HOLD/DISARMED, fresh heartbeat, PWM 999/999, STOP, inhibit, C/D isolation, brakes clamped.
2. Separately admit listed-identity `full_fc_readback.py`. Journal must print `LISTED_LUA_IDENTITY_PASS` and `EXECUTABLE_LUA_INVENTORY_UNPROVABLE`.
3. Separately admit a new 5MIN USB window on the new boot.
4. Separately admit a new 35MIN HOLD window after the new 5MIN PASS.

Do not claim the previous 5MIN or 35MIN PASS after reboot.

## 10. Tests

Package tests, cwd `DAY 41`:

`python -m unittest test_full_fc_readback test_web_manual_profile_transition test_lua_restart test_active_profile test_mavftp_directory test_lua_directory_completeness`

Count: 8 + 17 + 10 + 21 + 41 + 10 = 107. Result: 107/107 PASS. Log: `DAY 41/independent-acceptance/PACKAGE-107-TESTS.log` SHA256 `89ee3bf33128f904cab75f62cf838b9c1a21355f9aa77814f95ebb5569c6b3f2`.

Independent tests: `DAY 41/test_sd_lua_inventory_independent.py` SHA256 `b502b2f435b0419f109745b69cd276da0f0d2064c0b63f4711e5c60536a46a3a`. Result: 16/16 PASS. Log: `DAY 41/independent-acceptance/INDEPENDENT-SD-LUA-INVENTORY-TESTS.log` SHA256 `8885f93f382d23ae0a568b06480fb114c5903ffe7788245beb9f50ea6d4c600c`.

Independent coverage: accepted hashes, MAVFTP omit/autoload, merge ban, script read-only guards, live-mode refusal of a writable/non-drive root, fixture PASS with unchanged tree, hidden name recording, long name recording, extra autoload FAIL, hash mismatch FAIL, nested module `.lua` FAIL, output-inside-SD refusal.

No serial port was opened. No live SD card was attached.

## 11. Operator procedure

`DAY 41/SD-LUA-INVENTORY-OPERATOR-RUNBOOK.md` SHA256 `b6dde2ec9bd43b7668e7bc6cda6f1ec1504d2ab82abf9a9c6745c9dcd592e3c2`.

The runbook is the short Windows procedure: admission flags, Owner stop, full Pixhawk power-down including USB, power absence check, SD removal, hardware write-block, Windows read-only confirmation, inventory, hash/long/hidden/extra-Lua checks, safe eject, card return, Pixhawk/Owner restore, listed-identity readback, and new 5MIN/35MIN windows.

The procedure was not executed.

## 12. Required additional equipment

- Hardware USB SD write-blocker, or a card reader whose write-protect Windows reports as `IsReadOnly = True`
- USB card reader
- Windows PC

A plain card reader without honored write-protect is insufficient.

## 13. Remaining blockers

- Live SD inventory not run
- Hardware write-blocker must be present before operator start
- Live Lua hashes on the card remain UNCONFIRMED
- Live ROMFS contents UNCONFIRMED
- After the required FC power cycle, 5MIN USB and 35MIN HOLD must be re-accepted on the new boot
- Listed-identity readback after reinsert remains a separate admission

These blockers do not require another MAVFTP completeness cycle.

LIVE CHANGES: NONE.

---

## ЗВІТ CURSOR №1 | DAY41 — SD LUA INVENTORY ACCEPTANCE

- Candidate integrity: PASS (`e01561e3c77fb4b99977661b43f8eb65b473c9bc`, `SHA256SUMS` 28/28, readback `b59cc0c389c2068c615611d55b7203b7ae4046a12f09bfe658fc98052fc7ab85`, package `b5378fc3201e0a98680ed5258ba9b412eb7bc94e857d73556be6ea95d2230515`, exact diff 8 files from `bb70152`)
- MAVFTP limitation confirmed: YES. Rover 4.7.2 omits unlistable names; omitted `/APM/scripts/*.lua` still autoload; listed extra-Lua absence is not completeness; complete executable inventory via MAVFTP remains UNPROVABLE
- SD inventory method: PASS as the offline completeness method for the SD card. Live card inventory UNRUN
- Read-only protection: hardware write-blocker or reader with Windows `IsReadOnly=True` required. Ordinary Windows attach, SD LOCK alone, and a software read-only flag are insufficient
- PowerShell inventory script: `DAY 41/sd_lua_inventory.ps1` SHA256 `05f4ebdb51352e66d7614d6f571b54497d46ea8f37c4e8686bc6ecf49da9500e`. Writes only to Windows. Fixture runs left the tree unchanged
- Expected Lua hashes: MATCH accepted baseline. `ugv_brake.lua` `e94c97c5…` 14370; `rc_arbiter.lua` `21aec458…` 2308; `web_manual_command.lua` `727be38f…` 892. Live card hashes UNCONFIRMED
- Complete executable inventory verification: SD method accepted; live verification UNRUN; MAVFTP completeness UNPROVABLE; ROMFS live image UNCONFIRMED
- FC power-down requirements: Owner stop; main power, USB, and other Pixhawk sources off; LEDs/USB device absent; card removed only from unpowered FC. Not executed
- Post-boot acceptance requirements: previous 5MIN USB `15d60c33…` and 35MIN HOLD `c7e4ed7e…` do not transfer after FC power cycle. New listed-identity readback, new 5MIN USB, then new 35MIN HOLD
- Package107 tests: PASS 107/107
- Independent tests: PASS 16/16
- Operator procedure ready: YES. `DAY 41/SD-LUA-INVENTORY-OPERATOR-RUNBOOK.md`. Not executed
- Required additional equipment: hardware USB write-blocker or reader with honored write-protect; card reader; Windows PC
- Remaining blockers: live SD inventory unrun; write-blocker required at start; live card hashes unconfirmed; ROMFS live image unconfirmed; post-cycle 5MIN/35MIN and listed-identity readback still required
- GitHub SHA: `f199b038d9871912c814f0846f837db0573c439e` (`feature/ugv-day41-sd-inventory-independent-acceptance`)

SD INVENTORY METHOD ACCEPTANCE: PASS.

READY FOR OPERATOR ADMISSION: YES.

LIVE CHANGES: NONE.

КІНЕЦЬ ЗВІТУ CURSOR №1
