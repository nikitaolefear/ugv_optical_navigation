# DAY 41 — WEB MANUAL REMAINING BLOCKERS FIX

Offline targeted fix of the four residual independent-acceptance defects after the freshness fix. Live activation is not included. The independent acceptance report `DAY 41/WEB-MANUAL-INDEPENDENT-ACCEPTANCE.md` keeps its historical candidate and component pins, including `full_fc_readback.py` `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd` and observability candidate `9325251d505c98f3613b51840d66ac06865a8c90554017a840feed0441bb81a9`.

Baseline candidate: `a4ee0bb6dfa93bda04d7d80e618804271a50efd6` on `feature/ugv-day41-web-manual-freshness-fix`. Independent tests were not edited.

## Four remaining independent FAILs reproduced

From `DAY 41/independent-acceptance` against unmodified `a4ee0bb`:

1. `test_full_fc_readback_must_record_firmware_version`
2. `test_scripts_directory_must_reject_unexpected_lua`
3. `test_param_set_echo_must_be_discarded_before_fresh_read`
4. `test_observability_candidate_does_not_change_pwm_call_count` (PWM count still 8/8; the hash pin is the previous candidate `9325251d…`)

Items 1–3 are package defects and are fixed below. Item 4 is the frozen independent pin of the pre-token candidate. Independent tests were not changed to obtain PASS.

## Full FC readback

`DAY 41/full_fc_readback.py` SHA256 `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918`.

Previous independent acceptance of `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd` does not transfer.

- `AUTOPILOT_VERSION.flight_sw_version` is recorded.
- Anything other than Rover 4.7.2 fails closed before `FULL_FC_READBACK_PASS`.
- `require_brake_files()` rejects extra `*.lua` in `/APM/scripts` and in `/APM/scripts/modules`.
- File SHA256 mismatch still fails closed.
- No `PARAM_SET`. Exclusive serial ownership and Owner restore are unchanged.

## Profile transition PARAM_SET echo

`DAY 41/web_manual_profile_transition.py` SHA256 `4907f86546610060d8e81dc899bc6812353cd96094e0851a4a4b0b28eb705f6a`.

It pins the new readback hash. `LivePort.set_parameter` sends `PARAM_SET`, drains the FC `1/1` `PARAM_VALUE` echo, and flushes leftover serial. The echo is discarded. Confirmation is two later `PARAM_REQUEST_READ` replies that must match each other and the requested value. Delayed echo, stale `PARAM_VALUE`, wrong source, missing echo, or interruption leaves the journal `incomplete` and the transition BLOCKED.

## Active profile session identity

`profile_session = millis()` at Lua load is not enough by itself. Clock-correlated generation `millis`, PWM `999/999`, and parameter match can all be produced by an old Lua state that keeps sending after `COMMAND_ACK`.

The Lua-restart window now records `restart_before_boot_ms` from `SYSTEM_TIME.time_boot_ms` before `MAV_CMD_SCRIPTING`. `active_profile.py` SHA256 `9541c8edc30fcd61b4848e1edeaafa9081478df750a1db060f510c4217ff94ef` confirms a branch only when the session token is strictly greater than that floor. Fresh messages from the previous session are stale. Missing floor stays BLOCKED.

The observability candidate SHA256 remains `626683d99973ea028216e6781899f910a688b8734f3e63b23ce16af8109aa217`. That pin changed in the freshness fix because the report gained a load-time session token. PWM `set_output_pwm` count is unchanged (8/8). Brake control, APPLY/RELEASE/SERVICE checks, and `BRAKE_SERVICE_REQUIRED` are unchanged. The candidate is still not deployed.

## Tests

Packaged suite: 56 tests PASS (the previous 50 plus echo, extra-Lua, firmware, session-floor, and old-session regressions). No serial port was opened.

Independent 18, criteria unchanged: 17 PASS / 1 FAIL. The remaining FAIL is the frozen pin of candidate `9325251d…`. Independent tests were not edited.

## Remaining blockers

- Observability candidate is not on the FC.
- Live readback, transition, restart, and observation windows are unrun.
- Independent re-acceptance must update its candidate SHA pin to `626683d9…` with the session-token justification above. Historical pin `9325251d…` stays in the independent report.

READY FOR LIVE ACTIVATION remains NO.
