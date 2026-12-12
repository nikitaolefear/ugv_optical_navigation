# DAY 41 — WEB MANUAL PROFILE TRANSITION ACCEPTANCE

Independent offline acceptance package. Live activation is not part of this acceptance.

## Scope

Accept or reject the offline profile-transition package on this branch. Do not SSH to the Pi, write FC parameters, restart services, deploy Lua, start WEB MANUAL, RELEASE, ARM, move, or remove inhibit.

## Checks

| Check | Expected | Result to record |
|---|---|---|
| `SHA256SUMS` | `sha256sum -c SHA256SUMS` from `DAY 41` matches | PASS / FAIL |
| Launcher pin | `start_web_manual.py` is `bbf69ebc83d757aa73a957a7e99ed96cff40044216393e203a769144496472d9` | PASS / FAIL |
| Stage B selector | Accepted `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488` contains `VESC_ISOLATED_WEB_MANUAL` | PASS / FAIL |
| Boot identity | Launcher reads `/proc/sys/kernel/random/boot_id` and passes that value as `--functional-brake-boot-id` | PASS / FAIL |
| Write set | Only `UGVB_SERVICE` and `UGVB_APPLY_ONLY` can be written | PASS / FAIL |
| Forward order | Service 3, readback, then apply-only 0, readback | PASS / FAIL |
| Return order | Apply-only 1, readback, then service 0, readback | PASS / FAIL |
| Lua gate | Hash mismatch refuses before any write | PASS / FAIL |
| Admission gate | A missing operator flag refuses | PASS / FAIL |
| Partial window | Failed second write leaves the journal incomplete and does not retry | PASS / FAIL |
| RELEASE | Forbidden while the transition is incomplete, and forbidden by this tool after the parameter window | PASS / FAIL |
| Traction | No ARM, mode change, or RC override in the executable | PASS / FAIL |
| Recovery | `recover-hold-only` restores the HOLD-only pair | PASS / FAIL |
| Tests | 22 targeted tests PASS, no Pixhawk | PASS / FAIL |
| Install | Launcher and drop-in remain uninstalled | PASS / FAIL |

## Decision

READY FOR INDEPENDENT OFFLINE ACCEPTANCE can be YES only when every row above is PASS.

READY FOR LIVE ACTIVATION stays NO. The remaining live blockers are the unrun full FC readback on this boot, unconfirmed active Lua hashes, the missing approved Lua restart, the uninstalled launcher, and `BRAKE_SERVICE_REQUIRED`.

LIVE CHANGES: NONE.
