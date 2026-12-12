# ЗВІТ CURSOR №1 | DAY41 — FULL LIVE FC READBACK

Дата: 12.12.2026. Одне admitted exclusive read-only вікно. PARAM_SET, Lua deployment, Lua restart, FC reboot, SET_MODE, WEB MANUAL activation, brake RELEASE, ARM, movement, STOP RESET, inhibit removal, ExternalNav TX, Stage C/D installation і main merge не виконувалися. Автоматичного повтору readback не було.

## Baseline

| Item | Expected | Observed |
|---|---|---|
| Candidate | `9296d5c4e549d38a2e95c3f61057d94131df2d57` | accepted tool tree unchanged |
| Independent acceptance | `bf769b40f7f5362bc01b0d35456e4f3f8c410493` | worktree created from this SHA |
| Package SHA256 | `34aee8f92ed66e71f48fc09c88fc80c5c792dab167b61be7ea48b7a174b931cb` | `DAY 41/SHA256SUMS` match, 23/23 |
| `full_fc_readback.py` | `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918` | Windows, inbox і root staging match |
| 35MIN HOLD report | `c74ce9764eeaab118b5ddcb5c383d9c29386d0b4` | 1051/1051, 2100.230 s, max gap 2.239 s |
| Pi boot | `bb644826-93ac-4107-9403-bb0d58db7583` | unchanged before, during and after |
| Stage B | ACCEPTED | freshly read `ACCEPTED` before and after |
| Pre-window Owner | PID 17157, NRestarts 0 | confirmed |
| 5MIN USB | 212/212 PASS | evidence SHA256 `15d60c33a0ad49836912a717909e9fa0c51c7ed477bd8083072e7165ce052b52` |
| 35MIN HOLD evidence | PASS | SHA256 `c7e4ed7e188f61a96f755e53dae6893a2fe75c493e30d1d26c446b9abaa91b2d` |

Pinned exclusive-window dependencies matched: `exclusive_readback.py` `ddcdeb6bd23eba0082031e7a831f64635de987b400ff4f588301d02d02d6f888`, `hold_observer.py` `ffdce15f187a893fed6bc50fc8129f1d40bd2900af0d8c1d978d243b8f91ad12`, `clear-backend-sock` `eab18681c77175e8a239343616d5d5ef551ed3207a3b837793036a77c8a50c03`, `record_hold_stability.py` `38344787c0955b4c7a658936321d41931c7501ad51c3fd2b781a74b4f7ee40be`. Installed IPC `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`, `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`, `start_hold_only.py` `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7`.

## Preflight

Read-only preflight at 14:41:21Z: HOLD mode 4, DISARMED, PWM 999/999 fresh, STOP latched, trusted inhibit, movement blocked, `BRAKE_SERVICE_REQUIRED`, ExternalNav TX off / sent 0, sole serial owner PID 17157, USB events empty, FC uptime 8396923 ms. Last accepted 35MIN HOLD end uptime was 7633923 ms, so there was no FC uptime regression. No HOLD recorder and no exclusive readback unit were running. Idle SSH shells from 192.168.110.7 remained open and were not stopped.

`check_hold_only.py` before the window returned `ready=false` only because `fc_apply_only` was false: Owner diagnostics still published `UGVB_APPLY_ONLY=null`. All other checker gates were true. This `ready=false` was recorded and was not treated as a live HOLD-only PASS.

## Operator admission

Fresh separate admission was obtained after preflight. The operator confirmed physical rover fixation, C/D isolation, physical clamp of both brakes, independent STOP, operator presence, and authorized one controlled Owner stop and restore for read-only readback. The previous HOLD recorder admission was not reused. The operator refreshed sudo in their own SSH terminal. `sudo -n true` then succeeded.

## Exclusive window

Root staging `/var/tmp/ugv-day41-full-readback-root.IZv4UgXu` verified 5/5 hashes. One `systemd-run` of the accepted tool ran from 14:43:30Z to 14:44:36Z and exited 1. Source `1/1` returned the seven parameters and `AUTOPILOT_VERSION`. MAVFTP capability `0x20` was advertised. Directory listing then failed closed with `Unsupported FTP directory entry`. The tool did not print the raw listing, so the exact rejected entry is unknown. Lua files were not opened. No automatic retry was made.

The accepted restore path ran in `finally`. `OWNER_RESTORED 125125` and `POST_RESTORE_60S_PASS` were printed. `FULL_FC_READBACK_PASS` was not printed.

## Fresh FC values

| Field | Actual | Expected HOLD-only | Match |
|---|---|---|---|
| `UGVB_SERVICE` | 0.0 | 0 | YES |
| `UGVB_APPLY_ONLY` | 1.0 | 1 | YES |
| `UGVB_CH_APPLY` | 999.0 | 999 | YES |
| `UGVB_CH_RELEASE` | 2000.0 | 2000 | YES |
| `RC_OPTIONS` | 34.0 | bit mask 2 set; record integer | YES (`34 & 2 != 0`) |
| `SERVO5_FUNCTION` | 94.0 | 94 | YES |
| `SERVO6_FUNCTION` | 95.0 | 95 | YES |
| `flight_sw_version` | 67568383 (`0x040702FF`) | Rover 4.7.2 | YES |
| MAVFTP capability | true | `0x20` | YES |
| `/APM/scripts/ugv_brake.lua` | UNREAD | `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7` | UNCONFIRMED |
| `/APM/scripts/modules/rc_arbiter.lua` | UNREAD | `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946` | UNCONFIRMED |
| `/APM/scripts/modules/web_manual_command.lua` | UNREAD | `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d` | UNCONFIRMED |
| Extra Lua files | UNREAD | none unexpected | UNCONFIRMED |

File identity on the FC was not obtained. Matching hashes would still not prove the active runtime Lua branch.

## HOLD restoration

Owner 17157 → 125125. Post-restore sample at 14:44:54Z: boot unchanged, HOLD/DISARMED, PWM 999/999, STOP latched, inhibit true, movement blocked, ExternalNav TX off / sent 0, sole serial owner 125125, NRestarts 0, USB events empty, FC uptime 8609923 ms. Gateway 974 and auth 1386 remained active, NRestarts 0. Stage B phase remained `ACCEPTED`. Staging created for this window was removed from the Pi after the journal was copied to Windows.

`check_hold_only.py` after restore:

- default invocation: `ready=false`, only `fc_apply_only=false`, because Owner diagnostics still publish `UGVB_APPLY_ONLY=null`;
- `--operator-apply-only-readback 1` using the fresh exclusive value `1.0` from this window: `ready=true`, all checks true.

The default `ready=false` is the current Owner publication gap. It is not replaced by the historical DAY 40 `1/0` readback.

## Evidence

Windows: `C:\Users\user\Documents\UGV-Day41-secure-20261212\full-live-fc-readback\`.

- Journal SHA256 `848b32626f775545d05de0cc2801f27d7a343a8a7982676e4fd86b5f8e2ad6ce`
- Evidence `SHA256SUMS` SHA256 `a8ee093a21e015cd9774512dde5805aab9dcd11cf1e0a5242ac580885b177f9d`

## Remaining blockers

- Active FC Lua hashes and extra-Lua inventory remain unconfirmed because MAVFTP listing failed closed.
- `FULL_FC_READBACK_PASS` was not reached.
- Default `check_hold_only.py` remains `ready=false` without Owner publication of `UGVB_APPLY_ONLY`.
- WEB MANUAL activation, physical brake acceptance and live motion were not run.

---

## ЗВІТ CURSOR №1 | DAY41 — FULL LIVE FC READBACK

- Preflight: PASS. Boot unchanged, Stage B ACCEPTED, HOLD/DISARMED, PWM 999/999, STOP, inhibit, movement blocked, ExternalNav TX OFF, sole serial owner 17157, no HOLD recorder. `check_hold_only.py` `ready=false` recorded: missing fresh Owner publication of `UGVB_APPLY_ONLY`.
- Operator admission: PASS. Fresh separate admission after preflight. HOLD recorder admission not reused.
- Accepted tool integrity: PASS. Package 23/23, `full_fc_readback.py` `41eaee7e8aad7d8dea7728d212eb219f76d12d12e01177775554a903a06b6918`, exclusive-window pins 4/4, root staging 5/5.
- Exclusive serial window: OPENED ONCE, then FAIL-CLOSED. Exit 1. No automatic retry.
- Firmware version: Rover 4.7.2. `flight_sw_version=67568383` (`0x040702FF`).
- MAVFTP capability: YES (`0x20` advertised). Listing failed closed before file reads.
- UGVB_SERVICE: 0.0
- UGVB_APPLY_ONLY: 1.0
- UGVB_CH_APPLY: 999.0
- UGVB_CH_RELEASE: 2000.0
- RC_OPTIONS: 34.0, mask 2 set
- SERVO5_FUNCTION: 94.0
- SERVO6_FUNCTION: 95.0
- Three Lua hashes: UNCONFIRMED. Files were not read.
- Extra Lua files: UNCONFIRMED. Directory listing failed with `Unsupported FTP directory entry`.
- Owner restoration: PASS. `OWNER_RESTORED 125125`, `POST_RESTORE_60S_PASS`.
- New Owner PID: 125125
- Post-restore acceptance: PASS. HOLD/DISARMED, PWM 999/999, STOP, inhibit, movement blocked, TX OFF, sole serial owner, NRestarts 0, Stage B ACCEPTED.
- check_hold_only.py ready: default `ready=false` because Owner `UGVB_APPLY_ONLY` is still unpublished. With the fresh exclusive readback `1`: `ready=true`.
- Safety gates: HOLD, DISARMED, STOP latched, trusted inhibit, movement blocked, PWM 999/999, ExternalNav TX OFF, sole serial owner, no RELEASE.
- Remaining blockers: Lua identity unconfirmed; `FULL_FC_READBACK_PASS` absent; default checker `ready=false`; WEB MANUAL / physical brake / live motion not run.
- Evidence SHA256: journal `848b32626f775545d05de0cc2801f27d7a343a8a7982676e4fd86b5f8e2ad6ce`; Windows `SHA256SUMS` `a8ee093a21e015cd9774512dde5805aab9dcd11cf1e0a5242ac580885b177f9d`
- GitHub SHA: `12b61c3ecf5d9a24e8232a569f0b062c6c97bc39` (`feature/ugv-day41-full-live-fc-readback`)

FULL LIVE FC READBACK: FAIL.

HOLD RESTORATION: PASS.

WEB MANUAL ACTIVATION: NOT RUN.

PHYSICAL BRAKE ACCEPTANCE: NOT RUN.

LIVE MOTION: BLOCKED.

КІНЕЦЬ ЗВІТУ CURSOR №1
