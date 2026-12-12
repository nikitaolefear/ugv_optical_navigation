# ЗВІТ CURSOR №1 | DAY41 — MAVFTP PARSER INDEPENDENT ACCEPTANCE

Дата: 12.12.2026. Незалежний агент приймання виправлення MAVFTP parser. Candidate files не змінювалися. Live Pi/FC/PARAM_SET/MAVFTP write/Lua/service/RELEASE/ARM/рух/inhibit/main merge не виконувалися. Live readback у цьому завданні не виконувався. Offline acceptance не є успішним live readback.

## 0. Baseline

| Item | Expected | Observed |
|---|---|---|
| Repository | `nikitaolefear/ugv_optical_navigation` | `origin` = `https://github.com/nikitaolefear/ugv_optical_navigation.git` |
| New candidate | `bb701521a7c4989c50b54909b98efa3a0cb54a08` | worktree HEAD `bb701521a7c4989c50b54909b98efa3a0cb54a08` |
| Source branch | `feature/ugv-day41-mavftp-parser-fix` | local and `origin` both `bb70152` |
| Current branch | `feature/ugv-day41-mavftp-parser-independent-acceptance` | created from the exact candidate SHA |
| Worktree | `C:\Users\user\UGV-Day30\day41-mavftp-parser-independent-acceptance` | candidate files unchanged |
| `full_fc_readback.py` SHA256 | `00c68b7178c31d82489f16e417bf23f7b2d8871fe31e29398cb15ac5ec3bb42a` | independent hash matches |
| Package SHA256 | `906a54d67582ce0cbf15a9a33a1e2740e7bdf5003f04465aa6f06b2436a203f6` | SHA256 of `DAY 41/SHA256SUMS` matches |
| Previous accepted candidate | `9296d5c4e549d38a2e95c3f61057d94131df2d57` | exact parent of the parser-fix commit |
| Previous independent acceptance | `bf769b40f7f5362bc01b0d35456e4f3f8c410493` | historical report left unchanged |
| Live readback FAIL | `60e88ed7d49bff4e2398bcccc54764f6efe575ec` | listing failed closed; Lua hashes UNCONFIRMED |
| Developer report | `DAY 41/MAVFTP-DIRECTORY-PARSER-FIX.md` | present; SHA256 `506891604c2689282f3ea5a37475782afdf48939d7c166dc41f43558ff409664` |

The candidate worktree `C:\Users\user\UGV-Day30\day41-web-manual-independent` remains at `bb70152` and was not edited.

## 1. Candidate integrity — PASS

`DAY 41/SHA256SUMS` has 25 entries. Independent SHA256 of every listed file matched. Zero mismatch, zero missing.

Pinned exclusive-window dependencies matched: `exclusive_readback.py` `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888`, `hold_observer.py` `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12`, `clear-backend-sock` `eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03`, `record_hold_stability.py` `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be`.

Exact diff from previous accepted candidate `9296d5c` touches only:

- `DAY 41/full_fc_readback.py`
- `DAY 41/web_manual_profile_transition.py` (`READBACK_PIN` only)
- `DAY 41/test_mavftp_directory.py`
- `DAY 41/SHA256SUMS`
- `DAY 41/WEB-MANUAL-INSTALL-MANIFEST.json`
- `DAY 41/FULL-FC-READBACK.md`
- `DAY 41/MAVFTP-DIRECTORY-PARSER-FIX.md`

`candidate/ugv_brake.lua` is unchanged at `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`. `set_output_pwm` remains 8/8. Brake control logic is unchanged.

## 2. Root cause verification

Exact live failed ListDirectory payload is absent. Live report `DAY 41/FULL-LIVE-FC-READBACK.md` records only the traceback `Unsupported FTP directory entry`. This acceptance does not treat a source-shaped fixture as an FC capture.

Independent source: ArduPilot tag `Rover-4.7.2`, commit `fb773567896014da007bca58358704d4a0d8516f`, `libraries/GCS_MAVLink/GCS_FTP.cpp`.

### `gen_dir_entry` (lines 158–201)

- Files: `snprintf(dest, space, "F%s\t%u%c", entry->d_name, (unsigned)st.st_size, (char)0)`.
- Directories: `snprintf(dest, space, "D%s%c", entry->d_name, (char)0)`.
- `%c` writes an explicit NUL. `snprintf` then writes its own terminator NUL.
- Return `-1` when `space < 3`, when `AP_FILESYSTEM_HAVE_DIRENT_DTYPE` and the entry is neither file/link nor directory, or when a file `stat` fails.
- The comment states the firmware drops such entries because that is easier than sending skip records to a GCS. Rover 4.7.2 does not emit MAVLink type `S`.

### `list_dir` (lines 203–284)

- Offset burn skips `readdir` entries until `request.offset` serializable entries have been counted. Unserializable entries (`needed_space < 0` or `needed_space > sizeof(request.data)`) are skipped and do not decrement the offset.
- Packing writes each accepted entry, then `index += required_space + 1`. `response.size = index`. That packed length includes the explicit NUL and the `snprintf` terminator, so consecutive records are separated by a double NUL. The last record also ends with a double NUL.
- `D.` and `D..` are ordinary directory records and count toward offset.
- EOF is NAK `EndOfFile` when offset burn exhausts `readdir`, or when packing produces `index == 0`. Empty ACK is not the firmware completion path.
- Transaction `data` is 239 bytes. `sizeof(request.data)` is that limit.

### Previous parser

The previously accepted parser required a trailing NUL, stripped one trailing NUL, and split on NUL. A Rover page `record + NUL + NUL` therefore produced empty tokens. Empty tokens raised `Unsupported FTP directory entry`. Independent source-shaped reproduction of that previous parser fails on a double-NUL fixture and still accepts a single-NUL spec fixture. That reproduction is not the live FC packet.

The previous `list_directory` also advanced offset by visible entries only, excluding `D.` / `D..`. Firmware offset counts those serialized directory records. After a successful parse, that accounting would desynchronize pagination.

## 3. Rover 4.7.2 source compatibility — PASS for received pages

The corrected walker consumes the first NUL as the record end and one optional extra NUL. That matches Rover 4.7.2 packing and still accepts a single-NUL MAVLink spec page. Mixed widths on one page are accepted. Triple NUL, leftover empty records, missing delimiters, and empty ACK fail closed.

`parse_ftp_reply` still uses the declared payload `size`, so MAVLink padding beyond `response.size` is not parsed as extra directory bytes.

## 4. Double-NUL handling — PASS

Independent fixtures:

- `Fugv_brake.lua\t14370\0\0` is accepted.
- `Dmodules\0\0` is accepted.
- A source-shaped first page `D.`, `D..`, `Fugv_brake.lua\t14370`, `Dmodules` with double NUL is accepted and yields the two visible entries.

## 5. Pagination — PASS for serialized records

`list_directory` now advances offset by every serialized record, including skipped `D.` / `D..` / `S`. Independent fixture: first page three serialized records, next request offset 3, then EOF at offset 4. ACK offset must equal the requested offset. A mismatched ACK offset is rejected.

Visible-only offset accounting would under-count a page that contains `D.` / `D..`. The corrected counter matches firmware offset burn of serializable entries.

Residual: `list_directory` does not itself reject a later page that repeats an earlier name. Duplicate `ugv_brake.lua` still fails `require_brake_files()`. ACK offset correlation remains the primary repeated-page gate.

## 6. EOF handling — PASS

Exact NAK payload `bytes([6])` completes the listing. Any other NAK, including EOF with an extra errno byte, is rejected. Empty ACK is not treated as EOF. Firmware `index == 0` and exhausted offset burn both produce that EOF NAK.

## 7. Directory completeness — BLOCKED

Firmware silently omits unserializable dirents and does not emit `S`. Offset counts only serialized entries. The client cannot see an omitted name.

On ChibiOS FATFS, `readdir` sets `d_type` to `DT_DIR` or `DT_REG`, so the non-file/non-directory drop is not the normal SD path. Two omit paths remain:

1. File `stat` failure after `readdir`. Lua `luaL_loadfile` of the same path would also be expected to fail, so that name is unlikely to become an active script. The listing still would not prove the dirent was absent.
2. A serialized record larger than 239 bytes. Offset burn skips it without counting. Packing leaves it unsent. Lua loader `load_all_scripts_in_dir` has no 239-byte listing constraint. A `.lua` name long enough that `Fname\tsize` plus the explicit NUL exceeds 239 bytes can be loaded from `/APM/scripts` or required from `/APM/scripts/modules` and still be absent from the MAVFTP listing.

Lua loader rules, independently read from Rover 4.7.2 `lua_scripts.cpp`: names shorter than 5, names starting with `.`, and names not ending in case-sensitive `.lua` are not auto-loaded from `SCRIPTING_DIRECTORY` (`/APM/scripts` on FATFS). Modules are loaded by `require`, not by that suffix scan. Extra-Lua detection therefore has to inventory both directories.

Because firmware can omit a loadable `.lua` name, a successful listing is not proof of the full Lua catalog. Extra-Lua absence is not proven. Directory completeness is **BLOCKED**.

This is a source-backed completeness limit. It is not a claim that the live FC currently holds such an omitted name. The live directory contents remain unread.

## 8. Malformed entry rejection — PASS

Independent negatives fail closed: unknown types, `S` with payload, empty names, tab/slash/backslash in names, non-ASCII, signed sizes, overflowing sizes, truncated pages, triple NUL, empty ACK, non-EOF NAK. `uint32` max and size `0` can be listed, then `read_file` rejects them by the evidence size limit.

## 9. Extra Lua detection — BLOCKED for catalog completeness

Listed unexpected `*.lua` in `/APM/scripts` and `/APM/scripts/modules` is still rejected. Documented skips do not hide a listed extra name. The case-sensitive `.lua` gate remains a Low residual, matching the Rover loader. A directory named `extra.lua` is not treated as a file by `require_brake_files()`.

The completeness BLOCKED finding is the missing proof that every loadable extra Lua name appears in the listing. Listed-name rejection itself still fail-closes.

## 10. Read-only operations — PASS

Readback still sends only `PARAM_REQUEST_READ`, `AUTOPILOT_VERSION_REQUEST`, and MAVFTP opcodes 1, 3, 4, 5, 14. Opcode 6 and paths outside the three files / two directories are rejected. Source contains no `param_set` / `param_set_send`. No serial port was opened in this task.

## 11. Previous safety checks — PASS

Preserved:

- Seven-parameter HOLD-only validation.
- Exact Rover 4.7.2 `flight_sw_version` gate before `FULL_FC_READBACK_PASS`.
- File SHA256 compared to the accepted hashes; local copies are not FC identity.
- Source identity pins verified before import.
- Exclusive serial ownership, trusted socket helper, Owner stop/restore, `OWNER_RESTORED`, `POST_RESTORE_60S_PASS`.
- Fail-closed admission: `--owner-down-admitted` and root required.
- HOLD/DISARMED heartbeat and stale-heartbeat rejection.
- Transition tool pins the new readback hash.

Residuals unchanged from the previous acceptance: HEARTBEAT `mav_type` is not checked; extra-Lua listing is case-sensitive `.lua`.

## 12. Tests

No serial port was opened.

| Suite | Result | Evidence |
|---|---|---|
| Previous package tests | 56/56 PASS | `DAY 41/parser-independent-acceptance/PACKAGE-56-TESTS.log` |
| Independent 18, criteria unchanged | 17 PASS / 1 FAIL | `DAY 41/parser-independent-acceptance/INDEPENDENT-18-TESTS.log` |
| Historical additional 31, files unchanged | 29 PASS / 2 FAIL | `DAY 41/parser-independent-acceptance/ADDITIONAL-31-REGRESSION-TESTS.log` |
| Developer `test_mavftp_directory.py` | 41/41 PASS | `DAY 41/parser-independent-acceptance/DEVELOPER-MAVFTP-TESTS.log` |
| Independent parser/pagination negatives and new pin check | 48/48 PASS | `DAY 41/parser-independent-acceptance/PARSER-INDEPENDENT-NEGATIVE-TESTS.log` |

The remaining independent 18 FAIL is the frozen historical pin `9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9`. That test was not modified. Independent SHA256 of the current observability candidate remains `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`.

The two historical additional FAILs are frozen pins of the previous readback `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918` and previous package `34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb`. Those historical tests were copied unchanged. Separate pin check: `DAY 41/parser-independent-acceptance/test_new_readback_pin.py`.

## 13. Separate verdicts

| Component | Verdict |
|---|---|
| MAVFTP parser correction | **PASS** |
| Full FC readback | **BLOCKED** |
| Package integrity | **PASS** |
| Read-only retry readiness | **NO** |

Parser correction is accepted for Rover 4.7.2 double-NUL pages, serialized-record pagination, EOF, and fail-closed malformed input. Full FC readback remains BLOCKED because listing completeness of the Lua catalog is not proven, live Lua hashes remain UNCONFIRMED, and this offline task did not open a live window. Offline parser PASS is not live readback PASS.

## 14. Remaining blockers

- Directory listing cannot prove the full Lua catalog while Rover 4.7.2 silently omits unserializable dirents.
- Extra Lua absence on the FC is therefore unproven.
- Exact live ListDirectory payload is still unknown.
- Live Lua hashes remain UNCONFIRMED.
- `FULL_FC_READBACK_PASS` was not reached in the previous live window and was not retried here.
- Historical independent pin `9325251d…` stays in the frozen independent test.
- Observability candidate is not deployed.

READY FOR LIVE READBACK RETRY ADMISSION remains NO.

Published acceptance commit: `d4f99986de6da999004d12926353f0dca6719e5b`. Remote branch `origin/feature/ugv-day41-mavftp-parser-independent-acceptance` matched that SHA after the first push.

LIVE CHANGES: NONE.

---

## ЗВІТ CURSOR №1 | DAY41 — MAVFTP PARSER INDEPENDENT ACCEPTANCE

- Candidate integrity: PASS (`bb701521a7c4989c50b54909b98efa3a0cb54a08`, `SHA256SUMS` 25/25, package SHA256 `906a54d67582ce0cbf15a9a33a1e2740e7bdf5003f04465aa6f06b2436a203f6`)
- Root cause verification: PASS as source-backed double-NUL defect. Exact live payload absent. Source-shaped reproduction is not an FC capture.
- Rover4.7.2 source compatibility: PASS for received ListDirectory pages (`GCS_FTP.cpp` tag `Rover-4.7.2` / `fb773567896014da007bca58358704d4a0d8516f`)
- Double-NUL handling: PASS
- Pagination: PASS for serialized records, including `D.` / `D..`
- EOF handling: PASS (exact NAK EOF; other NAK rejected; empty ACK rejected)
- Directory completeness: BLOCKED (firmware omits unserializable entries and does not emit `S`)
- Malformed entry rejection: PASS
- Extra Lua detection: listed unexpected `*.lua` rejected; catalog absence BLOCKED
- Read-only operations: PASS (opcodes 1/3/4/5/14; no PARAM_SET; no MAVFTP write)
- Previous safety checks: PASS (seven parameters, exact firmware, SHA256, source identity, exclusive serial, Owner restore, fail-closed)
- Package tests: PASS (56/56)
- Independent tests: 17 PASS / 1 FAIL (frozen historical candidate pin only)
- Additional negative tests: historical 31 = 29 PASS / 2 FAIL (frozen previous readback/package pins); independent parser/pagination negatives and new pin check 48/48 PASS
- Accepted readback SHA256: `00c68b7178c31d82489f16e417bf23f7b2d8871fe31e29398cb15ac5ec3bb42a`
- Accepted package SHA256: `906a54d67582ce0cbf15a9a33a1e2740e7bdf5003f04465aa6f06b2436a203f6`
- Remaining blockers: Lua catalog completeness unproven; live Lua hashes UNCONFIRMED; exact live payload unknown; live readback not retried
- GitHub report SHA: `d4f99986de6da999004d12926353f0dca6719e5b` (`feature/ugv-day41-mavftp-parser-independent-acceptance`)

MAVFTP PARSER ACCEPTANCE: PASS.

FULL FC READBACK ACCEPTANCE: BLOCKED.

READY FOR LIVE READBACK RETRY ADMISSION: NO.

LIVE CHANGES: NONE.

КІНЕЦЬ ЗВІТУ CURSOR №1
