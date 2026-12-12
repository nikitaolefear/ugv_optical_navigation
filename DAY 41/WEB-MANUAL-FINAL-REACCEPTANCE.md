# ЗВІТ CURSOR №1 | DAY41 — WEB MANUAL FINAL RE-ACCEPTANCE

Дата: 12.12.2026. Незалежний агент приймання виправленого пакета. Candidate files не змінювалися. Live Pi/FC/PARAM_SET/Lua/service/RELEASE/ARM/рух/inhibit/main merge не виконувалися. Live readback у цьому завданні не виконувався.

## 0. Baseline

| Item | Expected | Observed |
|---|---|---|
| Repository | `nikitaolefear/ugv_optical_navigation` | `origin` = `https://github.com/nikitaolefear/ugv_optical_navigation.git` |
| Candidate commit | `9296d5c4e549d38a2e95c3f61057d94131df2d57` | worktree HEAD `9296d5c4e549d38a2e95c3f61057d94131df2d57` |
| Source branch | `feature/ugv-day41-web-manual-freshness-fix` | candidate tree at that commit; local and `origin` both `9296d5c` |
| Current branch | `feature/ugv-day41-web-manual-final-reacceptance` | created from the exact candidate SHA |
| Worktree | `C:\Users\user\UGV-Day30\day41-web-manual-final-reacceptance` | candidate files unchanged |
| Package SHA256 | `34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb` | SHA256 of `DAY 41/SHA256SUMS` matches |
| Readback SHA256 | `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918` | independent hash matches |
| Previous independent report | `e6fcc53ee0496f170a9d39b1b2ba16086a7a000e` | historical report left unchanged |
| HOLD retry | `c74ce9764eeaab118b5ddcb5c383d9c29386d0b4` | 35 min HOLD retry PASS; 1051/1051; 2100.230 s; max gap 2.239 s; Owner PID 17157; NRestarts 0; USB errors 0 |
| `check_hold_only.py` | live baseline | `ready=false` because a fresh `UGVB_APPLY_ONLY` confirmation is absent. This task did not take a live readback. |

## 1. Package integrity

`DAY 41/SHA256SUMS` has 23 entries. Independent SHA256 of every listed file matched. Zero mismatch, zero missing.

Packaged inventory: `full_fc_readback.py`, `start_web_manual.py`, `web_manual_profile_transition.py`, `lua_restart.py`, `active_profile.py`, four developer test modules, `zzzz-day41-web-manual.conf`, `WEB-MANUAL-INSTALL-MANIFEST.json`, package documents including `WEB-MANUAL-FRESHNESS-FIX.md` and `WEB-MANUAL-REMAINING-BLOCKERS-FIX.md`, `candidate/ugv_brake.lua`, `candidate/build_candidate.py`.

`WEB-MANUAL-INSTALL-MANIFEST.json` SHA256 `f62edd47c36ac883b8abda9986ceb13dff0eba85995b5c072ba7b2673c13df08`. `"installed": false`. Lua restart command `42701` / `param1=3`. Candidate SHA256 `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`. Accepted `ugv_brake.lua` pin `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7`. Stage B `hold_runner.py` pin `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`. Rollback keeps inhibit and restores HOLD-only drop-in / `start_hold_only.py`.

Files present in `DAY 41/` but not in this package inventory: `BRAKE-SERVICE-READINESS.md`, `RESTORE-HOLD-AND-FC-READBACK.md`, `STARTUP-STATE-CHECK.md`, historical `WEB-MANUAL-INDEPENDENT-ACCEPTANCE.md`, and `independent-acceptance/`. They are prior notes or historical acceptance artifacts.

Pinned exclusive-window dependencies matched: `exclusive_readback.py` `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888`, `hold_observer.py` `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12`, `clear-backend-sock` `eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03`, `record_hold_stability.py` `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be`.

Accepted Lua modules: `rc_arbiter.lua` `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946`, `web_manual_command.lua` `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d`.

## 2. Stage B compatibility

Installed Stage B IPC SHA256 `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf` is the accepted `owner/disarm_control/ipc.py`. This package does not replace IPC.

Accepted `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488` already contains `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL` and requires `--brake-hold-only` without ARM / ExternalNav TX. Candidate launcher `start_web_manual.py` `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9` adds only that selector to the HOLD-only command. Production `start_hold_only.py` `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7` still has no isolated-cycle selector.

`zzzz-day41-web-manual.conf` is the HOLD-only drop-in with only the launcher path changed. Manifest destination still overwrites `ugv-hmi.service.d/zzzz-day30-4e59f5a.conf`. Not installed.

`BRAKE_SERVICE_REQUIRED` is not bypassed. HOLD-only Owner reports it while `isolated_service` is false. The package restores HOLD-only Owner after every exclusive window. `check_hold_only.py` requires `release_blocker == BRAKE_SERVICE_REQUIRED`. Current live checker `ready=false` is the missing fresh `UGVB_APPLY_ONLY` publication, not a Stage B incompatibility.

## 3. Full FC readback — PASS

Tool SHA256 `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918`. Previous independent acceptance of `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd` does not transfer.

Seven parameters remain the admission set: `UGVB_SERVICE`, `UGVB_APPLY_ONLY`, `UGVB_CH_APPLY`, `UGVB_CH_RELEASE`, `RC_OPTIONS`, `SERVO5_FUNCTION`, `SERVO6_FUNCTION`. HOLD-only expected `0/1/999/2000/94/95` plus RC_OPTIONS bit 2. Missing, non-finite, stale, or mismatched values fail closed.

Firmware: `AUTOPILOT_VERSION.flight_sw_version` is recorded. `firmware_ok()` accepts only exact Rover 4.7.2. Any other version, a non-int, or a missing version fails closed before `FULL_FC_READBACK_PASS`. HEARTBEAT `mav_type` is still not checked; that is a Low residual, not a fail of the 4.7.2 version gate.

FC source identity: `Link.receive` accepts only `1/1`. HEARTBEAT must remain HOLD/DISARMED; stale heartbeat >1.5 s fails.

MAVFTP: requires capability `0x20`. Opcodes are TerminateSession 1, ListDirectory 3, OpenFileRO 4, ReadFile 5, CalcFileCRC32 14. Opcode 6 and paths outside the three files / two directories are rejected. SHA256 of FC bytes is compared to the accepted hashes. A local repository copy is not used as FC identity.

Extra Lua: `require_brake_files()` rejects unexpected `*.lua` in `/APM/scripts` and in `/APM/scripts/modules`. Independent Rover 4.7.2 `lua_scripts.cpp` loads every directory entry whose name ends in `.lua`. Uppercase `.LUA` is not loaded by that case-sensitive check and is a Low residual of the listing gate.

Timeouts, exclusive serial ownership, trusted socket helper, Owner stop, restore, and `POST_RESTORE_60S_PASS` reuse the pinned exclusive window. `FULL_FC_READBACK_PASS` is printed only after restore. No `PARAM_SET`. Admission `--owner-down-admitted` and root are required. Source identity pins are verified before import.

The tool distinguishes file identity on the FC from runtime branch. Matching SHA256 does not claim APPLY-only versus WEB MANUAL is running.

## 4. Profile transition — PASS

Tool SHA256 `4907f86546610060d8e81dc899bc6812353cd96094e0851a4a4b0b28eb705f6a`. Pins the new readback hash. Writable names are only `UGVB_SERVICE` and `UGVB_APPLY_ONLY`.

Order matches `ugv_brake.lua`:

- Forward: service `3` confirmed, then apply-only `0`.
- Return: apply-only `1` confirmed, then service `0`.
- 0.40 s Owner-down lease before clearing APPLY-only. The tool does not send `UGVBRAKE03`.

`LivePort.set_parameter` sends `PARAM_SET`, drains FC `1/1` `PARAM_VALUE` echoes, waits a quiet interval after the first echo, flushes leftover serial, and resets the parser. Missing echo, wrong source, or interruption fail closed. Confirmation is two later `PARAM_REQUEST_READ` replies that must match each other and the requested value, then a full seven-parameter snapshot.

Independent negatives: delayed echo and duplicate echo are drained; stale old `PARAM_VALUE` cannot confirm the write; wrong-source echo does not count; missing echo is ambiguous; interrupted drain and interrupted transition leave the journal `incomplete`. RELEASE stays forbidden.

Residual, not a component FAIL: `Link.parameter` still accepts the first `PARAM_VALUE` for the requested name. Two matching reads are therefore not, by themselves, proof that a delayed echo is absent. The drain, flush, missing-echo fail-close, mismatch fail-close, and seven-parameter snapshot are the actual gates. A delayed echo of the requested value after a successful FC set is consistent with the stored value. A stale old value fails closed.

Partial / timeout / missing admission / Lua hash mismatch refuse or stop without retry. Unfinished journal blocks a new `to-web-manual`. `release_permitted()` and `traction_permitted()` are always false.

## 5. Lua restart — PASS

Tool SHA256 `83fbd56704a701b29c36728dcc336478a4227b5726f6a80d48f4d94f9a2c5a2e`.

Independent Rover 4.7.2 confirmation from the published sources:

- `GCS_Common.cpp` `MAV_CMD_SCRIPTING` dispatches to `AP_Scripting::handle_command_int_packet`.
- `SCRIPTING_CMD_STOP_AND_RESTART` (`param1 = 3`) sets `_restart = true` and `_stop = true` and returns `MAV_RESULT_ACCEPTED`.
- The scripting thread then leaves `lua_scripts::run`, prints `Scripting: stopped`, waits, prints `Scripting: restarted`, then constructs a new `lua_scripts` instance.

The tool requires firmware 4.7.2, `SCR_ENABLE=1`, matching files, PWM `999/999` before and after, `COMMAND_ACK` accepted, and both STATUSTEXT strings. ACK alone is not enough. It records `restart_before_boot_ms` from `SYSTEM_TIME.time_boot_ms` before `MAV_CMD_SCRIPTING`. Missing `SYSTEM_TIME` leaves that floor empty. Engine restart can still be journaled; later active-profile confirmation stays BLOCKED. The tool does not write `SCR_ENABLE`, does not reboot, does not retry. After success it prints `ACTIVE_PROFILE_UNCONFIRMED` and `RELEASE_FORBIDDEN`.

`COMMAND_ACK` is not proof of a new Lua session. `Scripting: restarted` is printed before the new Lua state loads scripts. Engine restart is not script initialization and is not the active branch.

Output safety, independently confirmed in Rover 4.7.2 `SRV_Channel.cpp`: `set_output_pwm` sets `have_pwm_mask`; `calc_pwm` then leaves the last PWM. Last PWM `999/999` is not mechanical clamp.

Live restart was not run. Offline mechanism PASS does not prove a live new Lua session.

## 6. Active profile confirmation — PASS (offline mechanism)

Tool SHA256 `9541c8edc30fcd61b4848e1edeaafa9081478df750a1db060f510c4217ff94ef`. Candidate SHA256 `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`. Candidate is not deployed.

Confirmation requires all of:

- journal phase `lua_restart_confirmed`;
- `restart_before_boot_ms` present;
- session token strictly greater than that floor;
- tokened `UGVB_PROFILE` text after the observation window opened;
- generation `millis` clock-correlated with `SYSTEM_TIME.time_boot_ms` from FC `1/1` within 2 s, and not before the session token;
- candidate SHA256, APPLY PWM `999/999`, matching branch, WEB MANUAL ready, no `Lua:` error.

Independent negatives that stay `ACTIVE_PROFILE_UNCONFIRMED`: `COMMAND_ACK` without restart confirmation; old session still publishing after ACK; delayed previous-session text; missing restart floor; missing `SYSTEM_TIME`; clock wraparound / reset; millis before the session token; `NOT_READY`; telemetry loss; `Lua:` error. Legacy texts without a session token do not confirm. The string `current` is not an identity. `restart_confirmed` and `session` are not hardcoded.

`observe()` copies `session_floor_ms` from the restart journal. If LivePort leaves `restart_confirmed` false, the journal phase can restore that flag, but `confirm()` still requires the session token, floor, and clock correlation. Mixed old and new tokens on the live path yield no unique session and stay unconfirmed.

If a live new Lua session is not proven, the tool stays BLOCKED. That live proof was not collected in this offline task. The offline mechanism no longer confirms an unproven session.

## 7. Lua control logic — PASS

Exact diff of accepted `ugv_brake.lua` `e94c97c5…` versus candidate `626683d9…` is observability only: load-time `profile_session = millis()`, `report_profile()`, branch/ready assignments, and `UGVB_PROFILE` texts. `set_output_pwm` count is 8/8. APPLY, RELEASE, SERVICE checks, lease, handoff predicates, and endpoint checks are unchanged. WEB MANUAL ready loop still reports before PWM once per second. GCS failure is `pcall`'d. Candidate is not deployed.

## 8. Launcher — PASS (prepared, not installed)

`start_web_manual.py` `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9`. Trusted inhibit, kernel boot ID, `--brake-hold-only`, `--observe-brake-pwm`, `--externalnav-observe-only`, `--isolated-brake-cycle VESC_ISOLATED_WEB_MANUAL`, current `--functional-brake-boot-id`. No ARM, no ExternalNav TX, no automatic resume. Not installed.

## 9. HOLD recovery — PASS (offline path; live UNVERIFIED)

Designed offline workflow: APPLY / physical clamp → `to-hold-only` or `recover-hold-only` → Lua restart `hold-only` → fresh `UGVB_PROFILE APPLY_ONLY` → launcher rollback to `start_hold_only.py` → `check_hold_only.py` expecting `BRAKE_SERVICE_REQUIRED`. Restore reuses exclusive-window HOLD-only Owner. Inhibit remains. No automatic retry, no FC reboot as recovery, no Stage B rollback.

Live HOLD-only → WEB MANUAL → HOLD-only was not run. Current live `check_hold_only.py` `ready=false` remains until a fresh `UGVB_APPLY_ONLY` confirmation exists.

## 10. Candidate pin verification

Historical independent test `test_observability_candidate_does_not_change_pwm_call_count` still pins `9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9`. Independent SHA256 of the current candidate is `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`. PWM count still matches 8/8. The remaining independent FAIL is the frozen historical pin, not a control-logic change.

Historical test, historical independent report, and historical logs were left unchanged. Separate pin check: `DAY 41/final-reacceptance/test_new_candidate_pin.py`.

## 11. Tests

Packaged suite: 56/56 PASS. Evidence: `DAY 41/final-reacceptance/PACKAGE-56-TESTS.log`. No serial port was opened.

Independent 18, criteria unchanged: 17 PASS / 1 FAIL. The remaining FAIL is the frozen pin of candidate `9325251d…`. Evidence: `DAY 41/final-reacceptance/INDEPENDENT-18-TESTS.log`.

Additional independent negatives and the new pin check: 31/31 PASS. Evidence: `DAY 41/final-reacceptance/ADDITIONAL-NEGATIVE-TESTS.log`.

No missing production dependency was replaced with a mock to obtain PASS of live behaviour. Live Pi/FC tests are UNVERIFIED by restriction.

## 12. Component verdicts

| ID | Component | Verdict |
|---|---|---|
| A | Full FC readback | **PASS** |
| B | Profile transition | **PASS** |
| C | Lua restart | **PASS** offline mechanism; live restart UNRUN |
| D | Active profile confirmation | **PASS** offline fail-closed mechanism; live new Lua session UNRUN / remains UNCONFIRMED |
| E | Launcher | **PASS** (not installed) |
| F | HOLD recovery | **PASS** offline path; live UNVERIFIED |
| G | Full WEB MANUAL package | **PASS** as the offline corrected package |

A is not blocked by D. Readback is read-only, does not write parameters, does not restart Lua, and does not claim the running branch.

## 13. Remaining blockers

- Observability candidate is not on the FC.
- Live readback, transition, restart, and observation windows are unrun.
- Live new Lua session is not proven. Until that proof exists, active profile stays `ACTIVE_PROFILE_UNCONFIRMED`.
- `check_hold_only.py` remains `ready=false` without a fresh `UGVB_APPLY_ONLY` confirmation.
- Historical independent pin `9325251d…` stays in the frozen independent test.

These blockers keep live activation closed. They do not reopen the previously accepted read-only readback component after this independent re-acceptance of the new readback hash.

Residuals, not blockers of this offline re-acceptance:

- `PARAM_VALUE` is still not request-correlated after drain and flush.
- Readback firmware gate does not check HEARTBEAT `mav_type`.
- Extra-Lua listing check is case-sensitive `.lua`, matching the Rover 4.7.2 loader.
- `WEB-MANUAL-FINAL-PACKAGE.md` still says 43 tests; the packaged suite is 56.

---

## ЗВІТ CURSOR №1 | DAY41 — WEB MANUAL FINAL RE-ACCEPTANCE

- Candidate integrity: PASS (`9296d5c4e549d38a2e95c3f61057d94131df2d57`, `SHA256SUMS` 23/23, package SHA256 `34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb`)
- Stage B compatibility: PASS (IPC `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`, `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`, no IPC substitution, `BRAKE_SERVICE_REQUIRED` not bypassed)
- New readback acceptance: PASS
- Accepted readback SHA256: `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918`
- Firmware validation: PASS (exact Rover 4.7.2 `flight_sw_version`; mismatch fails closed before `FULL_FC_READBACK_PASS`)
- Extra Lua detection: PASS (unexpected `*.lua` rejected in `/APM/scripts` and `/APM/scripts/modules`)
- PARAM_SET echo: PASS (drain, flush, missing/wrong-source/stale/interrupted fail closed; two matching reads alone are not treated as sufficient)
- Session identity: PASS (token strictly after `restart_before_boot_ms`; old session, missing floor, wraparound, missing `SYSTEM_TIME` stay BLOCKED)
- Restart confirmation: PASS as engine restart only (`COMMAND_ACK` + `Scripting: stopped` + `Scripting: restarted`); ACK is not a new Lua session; live restart UNRUN
- Freshness: PASS (token, floor, `SYSTEM_TIME` correlation, window, 2 s decision; receive time alone does not confirm)
- Lua control logic: PASS (observability-only diff; `set_output_pwm` 8/8; APPLY/RELEASE/SERVICE/handoff unchanged)
- Candidate pin verification: historical independent FAIL remains on frozen pin `9325251d…`; independent SHA256 of current candidate `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217` recorded in a separate pin check
- Package56 tests: PASS (56/56)
- Independent18 tests: 17 PASS / 1 FAIL (frozen historical candidate pin only)
- Additional negative tests: PASS (31/31, including the new pin check)
- Remaining blockers: candidate not on FC; live windows unrun; live new Lua session unproven; `check_hold_only.py` `ready=false` without fresh `UGVB_APPLY_ONLY`
- Accepted full package SHA: `34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb`
- GitHub report SHA: `7f6a0c584c1084c697dc93c8b847dea3e62873f6` (`feature/ugv-day41-web-manual-final-reacceptance`)

FULL FC READBACK ACCEPTANCE: PASS.

FULL WEB MANUAL ACCEPTANCE: PASS.

READY FOR LIVE READBACK ADMISSION: YES.

READY FOR LIVE ACTIVATION: NO.

LIVE CHANGES: NONE.

КІНЕЦЬ ЗВІТУ CURSOR №1
