# DAY 38 — D6.12 startup completion

Date: 09.12.2026.

Base candidate: `579595160013dd949bf25b52571f5873ee9bacd6`.
Independent D6.11 report: `3bcf87dfc9eb06ecec4284e01a0e6cbc97dd3bbc` (`DAY 38/STAGE-D611-INDEPENDENT-ACCEPTANCE.md`).
This candidate does not change that report, the sealed D6.10 zip, main, the DAY37 backup, or the production-motion branch.

## FIX 1 — Production startup

The installed tree failed because `disarm_control.engine` was absent. The module is the git blob from commit `0783e1ff376c2b4dcc3fb4061aeecc60c79cee0c` (`Stage2 verified source checkpoint 2026-11-26`), path `hold_only_reconnect/package/disarm_control/engine.py`.

- SHA256 `fd0ff128852f509ff7b12310887fbfe49dabd094d6a4f5650e53d7ee244920ee`
- size 17622
- git blob `b3409628ea0e8fa32742f4e93448e13f050bb7c0`

`ledger_policy.py` from the same commit is shipped with it, because the engine imports `TERMINAL_SENT_REASONS` at import time.

- SHA256 `4e84131ef9c0bbafcfe99859da6a3b59f28b47d95d9bd93af4bcf2b6b41bb33e`
- size 4846
- git blob `1a5e208d8a351e759dafb13625321c2c527f7ddd`

Both files are new package targets on the frontend root and the owner root. Rollback removes them only when the installed bytes are these candidate bytes. No replacement engine was written. Older engine blobs were not used.

Unprivileged startup (`setpriv` uid/gid 65534, no inherited capabilities) imported the installed module at `/opt/ugv-disarm/package/disarm_control/engine.py` and constructed the installed `create_app`. Telemetry and the disarm client were mock objects. The engine class, `disarm_sender`, `UUID`, `finite`, and `Rejected` came from that file.

## FIX 2 — MissionBackend / HMI

`create_app` now binds a runtime already published by `attach_existing_owner_runtime`. It does not construct an Owner, a second MissionBackend, or a MAVLink connection, and it does not call prepare or start. If no runtime is published, the mission route stays unregistered.

The acceptance called `create_app` without passing `mission_desk`. The route was present. Anonymous `GET /api/mission/status` returned 401. An operator session returned 200 with phase not ready, `real_launch` false, and start blocked. Mission state stayed `inactive`. Sinks stayed the existing mock sink classes. `VESC_DUTY_LIMIT` stayed `0.02`. `real_output_enabled` stayed false.

A second attach is refused. A desk that points at a different MissionBackend is refused. The Stage B pin restore in `test_exact_baseline.py` still strips this binding and matches pin `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`.

The HMI process and the Owner process do not share memory. No new channel was added between them.

## FIX 3 — DISARM lifecycle

`DAY 38/stage-d612/hmi/disarm.js` is 3164 bytes, SHA256 `03430cb10100afb945c87349f526d7e469ee0faded1126bbe44cd721b5e05b39`.

POST body remains `{request_id}` only. A non-terminal delivery or observation (`QUEUED`, `UNKNOWN`, pending) is shown as unconfirmed. `DISARMED_OBSERVED` is described as a heartbeat observation, not command proof. Status recheck uses `GET /api/pixhawk/disarm/<request_id>` and does not POST again. A thrown fetch is shown as delivery and observation UNKNOWN, with no second DISARM.

The installed handler, with a mock gateway and the existing authorization, returned:

- anonymous POST 401
- observer POST 403
- bad CSRF 403
- extra `force` field 400
- operator POST 200, delivery `QUEUED`, observation `UNKNOWN`
- GET of the same request id 200, and the gateway saw `DISARM` then `STATUS` for that id

A browser page loading this file showed `Зв’язок обірвано. Доставка і стан UNKNOWN. Повторного DISARM немає.` when fetch threw. The recheck control then showed `Доставка: QUEUED. Спостереження: UNKNOWN. Результат не підтверджено.` The page had made one POST. The recheck did not make another.

Stage A file SHA256 `1480f63393e9a5c26d7a3a11e9e2a2f5348387ca760d04bf057105c7b4ce531c` is not in this tree. It was not read from the Raspberry Pi. Equivalence is UNCONFIRMED.

## FIX 4 — Early interruption recovery

Automatic reclaim still refuses an object that has no token and no recorded identity. Both probes still end with exit 1 and `Unconfirmed transaction state`. Gates, ownership checks, the exclusive lock, and the inhibit file are unchanged. `UGV_INSTALLER_PROBE` only stops the process. It does not bypass a gate.

`python3 bundle.py recover .` uses the same root, inhibit, inactive-unit, checksum, and lock gates. It does not install or replace production files. It records `preserved` with the device and inode just observed, then lets reclaim delete only a proven token-and-inode match. It exits 0 only when every preserved object is still the same inode, none of them gained this token, every live target digest is unchanged, and the inhibit file remains.

WSL2 (`Ubuntu-24.04`, systemd as pid 1), foreign file kept in both windows:

- `after_open_before_token`: kill -9, automatic rollback exit 1, recover exit 0, foreign inode unchanged
- `mkdir_before_token`: kill -9, automatic rollback exit 1 (`Unconfirmed transaction state: DAY 34`), recover exit 0, the directory and the file written inside it kept

Manual recovery is required for those two windows. Automatic cleanup of an unconfirmed object is not done.

## Package

`DAY 38/stage-d612/ugv-stage-cd-d612.zip`

- size 163058
- SHA256 `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b`
- targets 33, dependencies 11, bundle files 47

`DAY 37/stage-d610/ugv-stage-cd-d610.zip` remains size 147982, SHA256 `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446`.

Installer identity is separate from D6.10: workspace `/var/lib/ugv-day38-d612`, token `user.ugv_d612`, intent header `d612-v1`.

## Targeted WSL2 results

All 12 records passed on one run:

1. systemd is pid 1
2. missing inhibit refused, tree unchanged
3. non-root refused, tree unchanged
4. active `ugv-hmi-auth.service` refused, tree unchanged
5. wrong baseline refused
6. baseline restored after that gate
7. install matched the manifest candidate, engine digest included
8. unprivileged startup imported the installed engine
9. mission status, DISARM queued/recheck/force rejection, CSP, stale label `Застаріло`, then fresh
10. rollback restored the pre-install digests and removed the added engine
11. `after_open_before_token` recovered without deleting the foreign file
12. `mkdir_before_token` recovered without deleting the foreign directory or the file inside it

The temporary `ugv-hmi-auth.service` used for the active-unit gate was restored to `Type=oneshot` and `ExecStart=/bin/true`. It is inactive.

## Remaining blockers

- Stage A `disarm.js` equivalence is UNCONFIRMED.
- A separately started HMI process still has no mission route until an Owner runtime is published in that process. No second Owner and no second MAVLink connection were added.
- LIVE INSTALLATION BLOCKED. LIVE MISSION BLOCKED.
- Raspberry Pi modified: NO. Pixhawk modified: NO.
- Real motion outputs: NO. Optical navigation unchanged. VESC ±2% unchanged. Reverse blocked. Physical brakes UNKNOWN. Production velocity UNCONFIRMED. POWER1 PENDING.

TARGETED ACCEPTANCE: PASS
INDEPENDENT ACCEPTANCE: PENDING
