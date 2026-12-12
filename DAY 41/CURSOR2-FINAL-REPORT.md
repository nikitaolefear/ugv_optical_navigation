# DAY 41 — CURSOR №2 FINAL REPORT

Date: 12.12.2026.

Offline save and closure only. No new development, tests, audits, SSH, live changes, main merge, force push, or branch deletion.

Latest traction candidate preserved: `b01f16f7a75bbd23e43f7efee1465a471fa70ced`.

## Completed work

Local and remote SHAs match for every Cursor №2 feature branch below.

| Work | Branch | SHA | Notes |
|---|---|---|---|
| WEB MANUAL freshness fix | `feature/ugv-day41-web-manual-freshness-fix` (commit) | `a4ee0bb6dfa93bda04d7d80e618804271a50efd6` | Independent freshness 4/4. Report `WEB-MANUAL-FRESHNESS-FIX.md`. |
| Remaining WEB MANUAL blockers | `feature/ugv-day41-web-manual-freshness-fix` (tip) | `9296d5c4e549d38a2e95c3f61057d94131df2d57` | Firmware, extra Lua, PARAM_SET echo, session floor. Report `WEB-MANUAL-REMAINING-BLOCKERS-FIX.md`. Independent pin `9325251d…` still FAIL by design. |
| WEB MANUAL independent acceptance pin | `feature/ugv-day41-web-manual-independent-acceptance` | `e6fcc53ee0496f170a9d39b1b2ba16086a7a000e` | Historical FAIL report unchanged. |
| MAVFTP directory parser | `feature/ugv-day41-mavftp-parser-fix` | `bb701521a7c4989c50b54909b98efa3a0cb54a08` | Rover 4.7.2 double-NUL ListDirectory. Report `MAVFTP-DIRECTORY-PARSER-FIX.md`. |
| MAVFTP parser independent acceptance | `feature/ugv-day41-mavftp-parser-independent-acceptance` | `eef1e736ce7c092831bb8474301e1b7eadfb0ec2` | Not rewritten for completeness. |
| Lua directory completeness | `feature/ugv-day41-lua-directory-completeness` | `e01561e3c77fb4b99977661b43f8eb65b473c9bc` | Listed identity ≠ executable inventory. Report `LUA-DIRECTORY-COMPLETENESS-RESOLUTION.md`. |
| Real traction implementation | `feature/ugv-day41-real-traction-implementation` | impl `7c791d5c2a30956444c79960e7342495b9243518`; pin `f5d121c68c2d2165e08b7757b3ae36bfc3824e0d` | Owner `NAMED_VALUE_INT` milliduty ±0.02. 21/21. Report `REAL-TRACTION-IMPLEMENTATION.md`. |
| Production traction integration | same branch tip | impl `82ba276b0db9ce588d8c178cd00aa55f27e9d95b`; pin **`b01f16f7a75bbd23e43f7efee1465a471fa70ced`** | Owner loop, ARM/DISARMED state, brake coordination. 43/43. Report `REAL-TRACTION-INTEGRATION.md`. |

Related DAY41 refs left in place (not re-audited): D6.13 `4adff5ee5730c003fe5684342976be0fb820caa0`; SD inventory independent `242ebc9b909c450a4aa8e88df7bd4c5faac44059` (BLOCKED, no equipment); live FC readback `60e88ed7d49bff4e2398bcccc54764f6efe575ec`; WEB MANUAL final re-acceptance `bf769b40f7f5362bc01b0d35456e4f3f8c410493`.

## Remote SHA verification

`git ls-remote origin` matched local `rev-parse` for:

- `feature/ugv-day41-web-manual-freshness-fix` = `9296d5c4e549d38a2e95c3f61057d94131df2d57`
- `feature/ugv-day41-web-manual-independent-acceptance` = `e6fcc53ee0496f170a9d39b1b2ba16086a7a000e`
- `feature/ugv-day41-mavftp-parser-fix` = `bb701521a7c4989c50b54909b98efa3a0cb54a08`
- `feature/ugv-day41-mavftp-parser-independent-acceptance` = `eef1e736ce7c092831bb8474301e1b7eadfb0ec2`
- `feature/ugv-day41-lua-directory-completeness` = `e01561e3c77fb4b99977661b43f8eb65b473c9bc`
- `feature/ugv-day41-real-traction-implementation` = `b01f16f7a75bbd23e43f7efee1465a471fa70ced` (pre-closure tip; backup SHA after this closeout)

## Worktrees

DAY41 worktrees were inspected. Nothing was deleted.

| Path | Branch | HEAD | Status |
|---|---|---|---|
| `day41-web-manual-independent` | `feature/ugv-day41-real-traction-implementation` | `b01f16f7…` then this closeout | working tree used for closeout |
| `day41-mavftp-parser-independent-acceptance` | matching feature | `eef1e736…` | clean |
| `day41-sd-inventory-independent-acceptance` | matching feature | `242ebc9b…` | clean |
| `day41-full-live-fc-readback` | matching feature | `60e88ed7…` | clean |
| `day41-web-manual-final-reacceptance` | matching feature | `bf769b40…` | clean |
| `day41-hold-35min-retry` | matching feature | `c74ce976…` | clean |
| `day41-stage-d613` | `feature/ugv-day41-stage-d613-targeted-fixes` | `4adff5ee…` | clean |
| `web-manual-day41` | `feature/ugv-day41-web-manual-preparation` | `1413b466…` | clean |
| `stage-b-install-day40` | `feature/ugv-day41-startup-brake-service-readiness` | `c25b9319…` | **untracked kept:** `DAY 41/FULL-FC-READBACK-AND-BRAKE-PREPARATION.md`, `DAY 41/full_fc_readback.py`. Not deleted. Not merged into this backup. |

Older agent worktrees (DAY29–DAY40) remain attached and were not modified.

## Remaining software blockers

- Live `hold_runner` still needs an admitted `bind_serial_tick` attach. The module exists; it is not installed.
- WEB MANUAL HOLD Lua still forces brake APPLY outside HOLD/DISARMED. Mission Lua (`ugv_auto_traction.lua`) is not on the FC.
- Independent WEB MANUAL pin `9325251d…` remains a frozen FAIL; tests were not rewritten.
- Exact live MAVFTP ListDirectory payload was never captured.
- `GatedLinearMotion` still zeros duty when `armed=True` in HOLD-only; controlled mission is a separate admitted state, not a gate bypass.

## Remaining hardware blockers

- `BRAKE_POSITION_SENSOR_ABSENT`. PWM, ACK, and mock are not physical RELEASE.
- Operator-physical brake observation still required. Brake RELEASE is a separate admission. Not executed.
- VESC C/D isolation, mechanical restraint, independent STOP in reach.
- Live ARM, MANUAL, Owner fd attach: later admissions. Not executed.
- SD inventory BLOCKED (no equipment). Does not erase the traction software candidate.
- Offline implementation is not live-motion readiness.

## Backup

Branch: `backup/ugv-day41-20261212-cursor2`.

Closeout: `c08add255f54ec3053084e223f0bc7cba9486861`.

Final backup SHA is the pushed tip of that backup branch after this pin.

LIVE MOTION: BLOCKED.

LIVE CHANGES: NONE.
