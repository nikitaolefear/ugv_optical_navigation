# DAY 41 — WEB MANUAL FRESHNESS FIX

Offline targeted fix of independent acceptance defect 1. Live activation is not included. The independent acceptance report `DAY 41/WEB-MANUAL-INDEPENDENT-ACCEPTANCE.md` and its FAIL are unchanged.

Baseline candidate: `1413b46624555397b176dabe61e3127e416cee4e`. Independent report: `e6fcc53ee0496f170a9d39b1b2ba16086a7a000e`.

## Seven independent FAILs reproduced

From `DAY 41/independent-acceptance` against the unmodified baseline:

1. `test_delayed_previous_session_text_must_not_confirm`
2. `test_lua_millis_must_be_bound_to_the_new_session`
3. `test_live_observation_must_not_hardcode_restart_or_session`
4. `test_duplicate_same_branch_from_unknown_session_must_not_confirm`
5. `test_param_set_echo_must_be_discarded_before_fresh_read`
6. `test_full_fc_readback_must_record_firmware_version`
7. `test_scripts_directory_must_reject_unexpected_lua`

Items 1–4 are the freshness defects. Items 5–7 live in `web_manual_profile_transition.py` and `full_fc_readback.py` and were not changed.

## Mechanism

The observability candidate now emits `UGVB_PROFILE <branch> <session> <millis>`. `session` is `millis()` captured once when this Lua state loads. Generation `millis` is the report time. Neither field alone is session identity.

`active_profile.py` confirms a branch only when all of these hold:

- Journal phase `lua_restart_confirmed` from the prior Lua-restart window (ACK plus `Scripting: stopped` / `Scripting: restarted`). This window does not send `MAV_CMD_SCRIPTING` and ignores `COMMAND_ACK`.
- Serial flush and parser reset immediately before the observation window, after evidence I/O.
- A tokened `UGVB_PROFILE` text received after the window opened, not later than 2 s before the decision.
- Observation `session` is that integer token. The string `current` is rejected.
- Generation `millis` is within 2 s of `SYSTEM_TIME.time_boot_ms` from FC `1/1`, and is not before the session token.
- Candidate SHA256, APPLY PWM `999/999`, and parameter match. `restart_confirmed` is computed from those facts plus the token and clock. It is not hardcoded.
- Ready branch matches the requested profile. `NOT_READY` and `Lua:` texts fail closed.

Legacy `UGVB_PROFILE <branch> <millis>` texts still parse so the independent `millis == 50` check remains valid. They have no session token and never confirm.

Brake `set_output_pwm` call count is unchanged (8/8). APPLY, RELEASE, SERVICE checks, and handoff predicates are unchanged.

`full_fc_readback.py` SHA256 remains `089bcb4051510dc242d875c91ea39c20ba3dbf873f5ec25cc46d82a1f9fee7fd`. Profile transition, Lua restart, and the launcher were not modified.

## Tests

Packaged suite: 50 tests PASS (the previous 43 plus freshness negatives in `test_active_profile.py`).

Independent 18, criteria unchanged: 14 PASS / 4 FAIL.

Independent freshness tests 4/4 PASS. Remaining independent FAILs are the three residuals outside this fix, plus the independent pin of the previous candidate SHA256 `9325251d…` (PWM count still matches; the hash pin is stale after the tokened report format).

## Remaining blockers

- `full_fc_readback.py` still does not record `flight_sw_version` and still allows extra `/APM/scripts/*.lua`.
- Profile-transition `PARAM_SET` echo is still not drained.
- Observability candidate is not deployed. Live confirmation needs the tokened candidate on the FC.
- Independent re-acceptance must update the candidate SHA pin.

READY FOR LIVE ACTIVATION remains NO.
