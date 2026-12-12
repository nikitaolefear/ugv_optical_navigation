# ЗВІТ CURSOR №2 | DAY41 — INDEPENDENT WEB MANUAL ACCEPTANCE

Дата: 12.12.2026. Агент приймання не є розробником кандидата. Candidate files не змінювалися. Live Pi/FC/PARAM_SET/Lua/service/RELEASE/ARM/рух/inhibit/main merge не виконувалися.

## 0. Baseline

| Item | Expected | Observed |
|---|---|---|
| Repository | `nikitaolefear/ugv_optical_navigation` | `origin` = `https://github.com/nikitaolefear/ugv_optical_navigation.git` |
| Candidate commit | `1413b46624555397b176dabe61e3127e416cee4e` | HEAD `1413b46624555397b176dabe61e3127e416cee4e` |
| Source branch | `feature/ugv-day41-web-manual-preparation` | candidate tree at that commit |
| Current branch | `feature/ugv-day41-web-manual-independent-acceptance` | confirmed |
| Worktree | `C:\Users\user\UGV-Day30\day41-web-manual-independent` | clean except this report, independent tests, evidence |
| Manifest SHA256 | `184b81369ef1c34657aeabcf5f78b6af0d869d6370be74fa63882386add427f9` | SHA256 of `DAY 41/SHA256SUMS` matches |
| Developer tests | 43/43 PASS | independently re-run: 43/43 PASS, no serial port |

## 1. Package integrity

`DAY 41/SHA256SUMS` has 21 entries. Independent SHA256 of every listed file matched. Zero mismatch, zero missing.

Packaged inventory (exact): `full_fc_readback.py`, `start_web_manual.py`, `web_manual_profile_transition.py`, `lua_restart.py`, `active_profile.py`, four developer test modules, `zzzz-day41-web-manual.conf`, `WEB-MANUAL-INSTALL-MANIFEST.json`, eight package documents, `candidate/ugv_brake.lua`, `candidate/build_candidate.py`.

`WEB-MANUAL-INSTALL-MANIFEST.json` SHA256 `75cd7e9c75a04331204aa3f43d3e6f4fd3014dd31260f7712e8203362050be0d`. `"installed": false`. Lua restart command `42701` / `param1=3`. Candidate SHA256 `9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9`. Accepted `ugv_brake.lua` pin `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7`. Stage B `hold_runner.py` pin `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`. Rollback keeps inhibit and restores HOLD-only drop-in / `start_hold_only.py`.

Files present in `DAY 41/` but **not** in this package inventory: `BRAKE-SERVICE-READINESS.md`, `RESTORE-HOLD-AND-FC-READBACK.md`, `STARTUP-STATE-CHECK.md`. They are prior DAY 41 notes, not claimed by `SHA256SUMS`.

Pinned exclusive-window dependencies matched: `exclusive_readback.py` `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888`, `hold_observer.py` `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12`, `clear-backend-sock` `eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03`, `record_hold_stability.py` `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be`.

Accepted Lua modules on disk: `rc_arbiter.lua` `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946`, `web_manual_command.lua` `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d`.

## 2. Stage B compatibility

Installed Stage B IPC SHA256 `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf` is the accepted `owner/disarm_control/ipc.py` (DAY 31 stale-socket pin). This package does not replace IPC.

Accepted `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488` already contains `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL` and requires `--brake-hold-only` without ARM / ExternalNav TX. Candidate launcher `start_web_manual.py` `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9` adds only that selector to the HOLD-only command. Production `start_hold_only.py` `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7` still has no isolated-cycle selector.

`zzzz-day41-web-manual.conf` is the HOLD-only drop-in with only the launcher path changed. Manifest destination still overwrites `ugv-hmi.service.d/zzzz-day30-4e59f5a.conf`. Not installed.

`BRAKE_SERVICE_REQUIRED` is not bypassed. HOLD-only Owner reports it while `isolated_service` is false (`owner_bridge.py`). The package restores HOLD-only Owner after every exclusive window. `check_hold_only.py` requires `release_blocker == BRAKE_SERVICE_REQUIRED`. If WEB MANUAL Owner start still returns that blocker, the runbook stops.

## 3. Component A — Full FC readback — PASS

Tool SHA256 `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd`.

Seven parameters are the admission set: `UGVB_SERVICE`, `UGVB_APPLY_ONLY`, `UGVB_CH_APPLY`, `UGVB_CH_RELEASE`, `RC_OPTIONS`, `SERVO5_FUNCTION`, `SERVO6_FUNCTION`. HOLD-only expected `0/1/999/2000/94/95` plus RC_OPTIONS bit 2. WEB MANUAL expected `3/0` with the other five unchanged. Missing, non-finite, stale, or mismatched values fail closed. Historical DAY 40 `1/0` is not accepted as this set.

FC source identity: `Link.receive` accepts only `1/1`. HEARTBEAT must remain HOLD/DISARMED; stale heartbeat >1.5 s fails.

MAVFTP: requires `AUTOPILOT_VERSION` capability `0x20`. Opcodes are TerminateSession 1, ListDirectory 3, OpenFileRO 4, ReadFile 5, CalcFileCRC32 14. Opcode 6 and paths outside the three files / two directories are rejected. SHA256 of FC bytes is compared to the **accepted** hashes, not the observability candidate. A local repository copy is not used as FC identity. CRC32 is cross-checked when the FC supports it.

Timeouts, exclusive serial ownership, trusted socket helper, Owner stop, restore, and `POST_RESTORE_60S_PASS` reuse the pinned exclusive window. `FULL_FC_READBACK_PASS` is printed only after restore. No `PARAM_SET`. Admission `--owner-down-admitted` and root are required.

The tool distinguishes file identity on the FC from runtime branch: a matching SHA256 does not claim APPLY-only versus WEB MANUAL is running. That is correct.

Residuals, not blockers of this independent read-only component:

- Firmware version is not recorded. `autopilot_version()` keeps only `capabilities`. `flight_sw_version` is later checked by `lua_restart.py`, not by this readback.
- `require_brake_files()` rejects extra Lua in `/APM/scripts/modules` but allows extra `.lua` in `/APM/scripts` besides `ugv_brake.lua`. ArduPilot Rover 4.7.2 loads every `*.lua` in `SCRIPTING_DIRECTORY`. Unexpected sibling scripts would also restart later.

These residuals do not make the seven-parameter plus three-file read-only admission unsafe. Live execution of this tool remains a separate operator admission.

## 4. Component B — Profile transition — PASS

Tool SHA256 `34e801eb506d8be3e9ba981f348496588c5dd9b7952a27e3bbd4863705454b15`. Pins the readback tool. Writable names are only `UGVB_SERVICE` and `UGVB_APPLY_ONLY`.

Order matches `ugv_brake.lua`:

- Forward: service `3` confirmed, then apply-only `0`. If Lua restarts between writes, APPLY-only is still 1.
- Return: apply-only `1` confirmed, then service `0`. If Lua restarts between writes, APPLY-only is already 1.
- 0.40 s Owner-down lease before clearing APPLY-only. The tool does not send `UGVBRAKE03`.

Partial / interrupted / timeout / missing admission / Lua hash mismatch refuse before or stop without retry. Unfinished journal blocks a new `to-web-manual`. `release_permitted()` and `traction_permitted()` are always false. Restored Owner remains HOLD-only, so RELEASE still returns `BRAKE_SERVICE_REQUIRED`. Wrong PARAM_VALUE source is rejected at `1/1`. Confirmation is a new `PARAM_REQUEST_READ` after `PARAM_SET`; a PARAM_SET echo is **not drained** (Medium residual, see defect 2). Full seven-parameter readback after each write still fails closed on mismatch.

An unfinished or unconfirmed transition does not permit RELEASE or traction.

## 5. Component C — Lua restart — PASS

Tool SHA256 `09c67dcc2021fd14c9469b76e66f37fda2b2016cf64c68235378792e8c18a9e9`.

Independent Rover 4.7.2 confirmation (not from the candidate docs alone):

- `GCS_Common.cpp` `MAV_CMD_SCRIPTING` `42701` dispatches to `AP_Scripting::handle_command_int_packet`.
- `SCRIPTING_CMD_STOP_AND_RESTART` (`param1 = 3`) sets `_restart = true` and `_stop = true` and returns `MAV_RESULT_ACCEPTED`.
- The scripting thread then leaves `lua_scripts::run`, prints `Scripting: stopped`, waits ~1 s, prints `Scripting: restarted`, then constructs a new `lua_scripts` instance.

The tool requires firmware 4.7.2, `SCR_ENABLE=1`, matching files, PWM `999/999` before and after, `COMMAND_ACK` accepted, **and** both STATUSTEXT strings. ACK alone is not enough. It does not write `SCR_ENABLE`, does not reboot, does not retry. After success it prints `ACTIVE_PROFILE_UNCONFIRMED` and `RELEASE_FORBIDDEN`. Partial parameter journal refuses restart.

Three scripts: `ugv_brake.lua` is the autostarted script; `rc_arbiter.lua` and `web_manual_command.lua` are `require()` modules. Restart stops every loaded script. During stop, `ugv_brake.lua` stops refreshing brake PWM.

Output safety, independently confirmed in Rover 4.7.2 `SRV_Channel.cpp`: `set_output_pwm` sets `have_pwm_mask`; `calc_pwm` then leaves the last PWM. Last PWM `999/999` is **not** mechanical clamp. The tool requires operator physical-clamp admission flags and does not treat PWM as physical proof. Package documentation is correct on this point.

Residual: `Scripting: restarted` is printed **before** the new Lua state loads scripts. Engine restart ≠ script initialization ≠ active branch. The tool does not claim the last two; `active_profile.py` is supposed to. `confirm_active_profile()` in `lua_restart.py` still treats missing `UGVB_HOLD_RX` as WEB MANUAL; it is not used by the live `restart()` path.

## 6. Component D — Active Lua profile — FAIL

Accepted original `ugv_brake.lua` `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7`. Observability candidate `9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9`.

Exact diff is observability only: `report_profile()` / `gcs:send_text` of `UGVB_PROFILE … <millis>`, plus `profile_name` / `profile_ready` assignments. `set_output_pwm` call count is unchanged. APPLY / RELEASE / SERVICE checks / handoff predicates are unchanged. WEB MANUAL ready loop inserts `report_profile(now)` **before** PWM once per second (Low residual timing). GCS failure is `pcall`'d.

Candidate is not deployed by this package. `active_profile.py` refuses unless FC `ugv_brake.lua` SHA256 is the candidate, not the accepted file. Full package live path therefore requires an out-of-package Lua deploy that this package honestly does not perform.

**Session freshness is not proven.** `confirm()` parses Lua `millis` and then ignores it. Freshness is only local `received_at` versus `window_opened_at` / 2 s. `LivePort.read_observation()` hardcodes `"session": "current"` and `"restart_confirmed": True`. Serial flush is at exclusive-port start, then parameter/FTP/PWM I/O runs **before** the observation timestamp. A delayed STATUSTEXT from the previous Lua session that arrives after that timestamp is accepted as the new branch.

The acceptance instruction is explicit: receive time and local buffer flush do not prove the message belongs to the new Lua session. If runtime session identity or freshness are not proven — FAIL.

Independent negative tests that state this criterion: 4/4 FAIL against the candidate (delayed previous-session text, unused millis, hardcoded session/restart, duplicates without a session token).

Wrong profile, `NOT_READY`, `Lua:` error, timeout, missing text, and no-retry **do** fail closed. RELEASE stays false even on a confirmed branch. That does not make an unproven confirmation acceptable.

## 7. Component E — Launcher — PASS (prepared, not installed)

`start_web_manual.py` `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9`. Trusted inhibit, kernel boot ID, `--brake-hold-only`, `--observe-brake-pwm`, `--externalnav-observe-only`, `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`, current `--functional-brake-boot-id`. No ARM, no ExternalNav TX, no automatic resume (`os.execv`). Independent STOP is a physical/runbook control, same as HOLD-only. Not installed.

## 8. Component F — HOLD-only recovery — PASS (offline path; live UNVERIFIED)

Designed offline workflow: APPLY / physical clamp → `to-hold-only` (apply-only 1 then service 0) or `recover-hold-only` for unfinished journals → Lua restart `hold-only` → fresh `UGVB_PROFILE APPLY_ONLY` (blocked by component D) → launcher rollback to `start_hold_only.py` → `check_hold_only.py` expecting `BRAKE_SERVICE_REQUIRED`. Restore reuses exclusive-window HOLD-only Owner. Inhibit remains. No automatic retry, no FC reboot as recovery, no Stage B rollback.

Live HOLD-only → WEB MANUAL → HOLD-only was not run (offline restriction). The prepared path does not bypass `BRAKE_SERVICE_REQUIRED`. Fresh branch confirmation on the return path is not acceptable until defect 1 is corrected.

## 9. Component G — Full WEB MANUAL package — FAIL

Integrity of the SHA256SUMS set is PASS. Several components are independently acceptable. The package cannot be accepted as a whole: active-profile session identity is not proven, the observability candidate is not on the FC, and live steps are unrun. Partial PASS of the full package is refused.

## 10. Independent tests

Original 43 developer tests: PASS. Evidence: `DAY 41/independent-acceptance/ORIGINAL-43-TESTS.log`.

Independent tests: `DAY 41/independent-acceptance/test_independent_negative_acceptance.py`, 18 tests, **11 PASS / 7 FAIL**. Evidence: `DAY 41/independent-acceptance/INDEPENDENT-TESTS.log`.

| Independent class | Result | Meaning |
|---|---|---|
| SafetyGatesTests (10) | PASS | FTP read-only, source `1/1`, unfinished no RELEASE, ACK≠restart, admission, wrong profile / NOT_READY / timeout / Lua error, launcher flags, PWM call count |
| FreshnessAcceptanceTests (4) | FAIL | session freshness not proven |
| ConfirmationRigorTests.lua_restart_command | PASS | `42701` / `param1=3` / Rover 4.7.2 decode |
| ConfirmationRigorTests remaining (3) | FAIL | PARAM_SET echo not drained; firmware not in readback; extra `/APM/scripts/*.lua` allowed |

No missing production dependency was replaced with a mock to obtain PASS. Live Pi/FC tests are UNVERIFIED by restriction, not by substitution.

## 11. Critical defects

### Defect 1 — Active profile session freshness (CRITICAL)

- File: `DAY 41/active_profile.py`
- Lines: `confirm()` 78–129 (`millis` parsed at 74–75, unused); `LivePort.read_observation()` 165–211 (`"session": "current"` at 186 and 203, `"restart_confirmed": True` at 199); flush at `run_live` 247 is not immediately before the observation window at 169.
- Reproduction: from `DAY 41/independent-acceptance`, `python -m unittest test_independent_negative_acceptance.FreshnessAcceptanceTests`. A `UGVB_PROFILE WEB_MANUAL` text with `received_at` after `window_opened_at`, `session="current"` (as LivePort always stamps), and Lua millis `50` from a previous session returns `confirmed=True`.
- Expected: `ACTIVE_PROFILE_UNCONFIRMED`. Receive time and local flush do not bind the text to the new Lua session.
- Actual: `ACTIVE_PROFILE_CONFIRMED`.
- Severity: Critical.
- Minimal recommended correction: bind confirmation to a unique post-restart session token (or equivalent that cannot be produced by the previous Lua state). Do not hardcode `restart_confirmed` / `session`. Do not treat local `received_at` as sufficient. Use Lua millis / token only if it is generated after the observed restart and cannot replay.

### Defect 2 — PARAM_SET echo not drained (MEDIUM)

- File: `DAY 41/web_manual_profile_transition.py`
- Lines: `confirm_write` 105–114; `LivePort.set_parameter` 219–228.
- Reproduction: source/AST inspection in `ConfirmationRigorTests.test_param_set_echo_must_be_discarded_before_fresh_read`. `set_parameter` sends `PARAM_SET` and returns; the next `parameter()` `receive()` accepts the first `PARAM_VALUE` for that name.
- Expected: PARAM_SET echo ignored; only a subsequent `PARAM_REQUEST_READ` reply accepted (package claim).
- Actual: echo can satisfy the first read. A later full seven-parameter read still fails closed on mismatch, and a rejected write with an old echo would not match the requested value.
- Severity: Medium. Does not open RELEASE.
- Minimal recommended correction: drain/flush `PARAM_VALUE` after `PARAM_SET`, then `PARAM_REQUEST_READ`, and accept only replies after that request.

### Defect 3 — Unexpected scripts in `/APM/scripts` (MEDIUM)

- File: `DAY 41/full_fc_readback.py`
- Lines: `require_brake_files` 158–175.
- Reproduction: listing with `ugv_brake.lua` plus `unexpected.lua` currently returns sizes instead of raising.
- Expected: fail closed; ArduPilot will load every `*.lua` in `/APM/scripts`.
- Actual: only duplicate/missing `ugv_brake.lua` and extra **module** Lua are rejected.
- Severity: Medium residual for read-only identity completeness.
- Minimal recommended correction: reject any unexpected `.lua` in `/APM/scripts`.

Firmware version not recorded by full FC readback is a Low residual for this tool’s own output, not a fail of the seven-parameter/file gate.

## 12. Component verdicts

| ID | Component | Verdict |
|---|---|---|
| A | Full FC readback — read-only admission | **PASS** |
| B | Profile transition | **PASS** |
| C | Lua restart | **PASS** |
| D | Active profile verification | **FAIL** |
| E | Launcher | **PASS** (not installed) |
| F | HOLD-only recovery | **PASS** offline path; live UNVERIFIED |
| G | Full WEB MANUAL package | **FAIL** |

A is not blocked by D. Their independence is confirmed: readback is read-only, does not write parameters, does not restart Lua, and does not claim the running branch.

---

## ЗВІТ CURSOR №2 | DAY41 — INDEPENDENT WEB MANUAL ACCEPTANCE

- Package integrity: PASS (`SHA256SUMS` 21/21, manifest SHA256 `184b81369ef1c34657aeabcf5f78b6af0d869d6370be74fa63882386add427f9`)
- Stage B compatibility: PASS (IPC `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`, `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`, no IPC substitution, `BRAKE_SERVICE_REQUIRED` not bypassed)
- Full FC readback: PASS
- MAVFTP: PASS (capability `0x20`, read-only opcodes 1/3/4/5/14, SHA256 of FC bytes)
- Profile transition: PASS (order, partial/timeout/admission/recovery, RELEASE forbidden)
- Lua restart: PASS (`MAV_CMD_SCRIPTING` 42701 param1=3 independently confirmed on Rover 4.7.2; ACK ≠ engine restart ≠ script init ≠ branch)
- Output safety: PASS as documented — last PWM holds via `have_pwm_mask`; PWM is not physical clamp
- Active profile session freshness: FAIL
- Observability diff: PASS for control logic (PWM/APPLY/RELEASE/handoff unchanged); candidate not deployed
- Launcher: PASS (prepared, not installed)
- Recovery: PASS offline HOLD-only path; live workflow UNVERIFIED
- Original 43 tests: PASS
- Independent tests: 18 ran; 11 PASS / 7 FAIL (freshness + confirmation residuals)
- Critical blockers: active-profile session identity/freshness not proven (`DAY 41/active_profile.py`)
- Accepted component SHA: `full_fc_readback.py` `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd`
- Accepted full package SHA: none
- GitHub report SHA: this branch HEAD (`feature/ugv-day41-web-manual-independent-acceptance`)

FULL FC READBACK ACCEPTANCE: PASS.

INDEPENDENT WEB MANUAL ACCEPTANCE: FAIL.

READY FOR LIVE READBACK ADMISSION: YES.

READY FOR WEB MANUAL LIVE ACTIVATION: NO.

LIVE CHANGES: NONE.

КІНЕЦЬ ЗВІТУ CURSOR №2
