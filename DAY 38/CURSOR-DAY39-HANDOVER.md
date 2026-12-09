# DAY 39 handover

From: DAY 38 closeout, 09.12.2026.
Next session: 10.12.2026.
Do not open a new development stage before the independent check below. Do not merge this checkpoint to `main`.

## D6.12 SHA and status

- Candidate: `a18bb6037dfaa5da47cf3d584898c4f507de5b70`
- Branch: `feature/ugv-day38-stage-d612-startup-completion`
- Backup: `backup/ugv-day38-20261209-cursor` (development checkpoint, not a production release)
- Package: `DAY 38/stage-d612/ugv-stage-cd-d612.zip`
- Package SHA256: `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b` (163058 bytes)
- Detail: `DAY 38/STAGE-D612-STARTUP-COMPLETION.md`
- Targeted acceptance: PASS
- Independent acceptance: PENDING

The functional candidate is `a18bb60`. The day-end commit adds only this handover set. The package bytes are the same.

## First next step — independent acceptance

Check out `a18bb6037dfaa5da47cf3d584898c4f507de5b70` in a clean worktree. Read `DAY 38/STAGE-D612-STARTUP-COMPLETION.md`. Repeat only the D6.12 targeted checks in isolated WSL2:

1. Package SHA256 and the shipped engine digest `fd0ff128852f509ff7b12310887fbfe49dabd094d6a4f5650e53d7ee244920ee`.
2. Installed startup under an unprivileged uid, using that engine.
3. Mission status from `create_app` with no hand-passed desk, one published OwnerRuntime, existing authorization.
4. DISARM queued, GET recheck of the same `request_id`, final unconfirmed result, and network failure. Mock hardware only.
5. HMI fresh, stale, and recovery under the current CSP.
6. Both early SIGKILL windows, then `python3 bundle.py recover .`, with the foreign file and directory still present.
7. Install and rollback of `ugv-stage-cd-d612.zip`, with the existing gates, auth, CSRF, and mock-only outputs.

Do not repeat the historical audit. Do not mark a check PASS unless that run finished. Do not claim Stage A `disarm.js` equivalence: `1480f63393e9a5c26d7a3a11e9e2a2f5348387ca760d04bf057105c7b4ce531c` is not in the tree. Do not contact the Raspberry Pi. Its disk is full.

## Unresolved production dependencies

- Stage A `disarm.js` is absent locally. Equivalence stays UNCONFIRMED.
- The HMI process and the Owner process do not share memory. The mission route exists only after `attach_existing_owner_runtime` in that process. No second MAVLink connection was added.
- POWER1 is PENDING.
- The post-repair 5-minute acceptance and the 35-minute HOLD acceptance are not closed. The 35-minute HOLD previously failed on the USB/Pixhawk path.
- Stage B live installation is BLOCKED.
- Physical optical 2 m is PENDING. Optical navigation code is unchanged.
- Physical brakes are UNKNOWN. Production velocity is UNCONFIRMED.
- LIVE INSTALLATION and LIVE MISSION stay BLOCKED.

## DISARM lifecycle

The candidate shows QUEUED, UNKNOWN, and other non-terminal states as unconfirmed. Status recheck is the existing GET with the same `request_id`. A network failure stays UNKNOWN and does not send another DISARM. A confirmed DISARM is not shown without the standard observation. There is no automatic ARM, force-disarm, or authorization bypass. Endpoint semantics are unchanged. Hardware in the acceptance was mocked.

## Installer recovery

Automatic reclaim still refuses an untokened object. Both early windows exit 1 with `Unconfirmed transaction state`. Manual recovery is `python3 bundle.py recover .` under the same root, inhibit, inactive-unit, checksum, and lock gates. It records the observed device and inode and deletes only a proven token-and-inode match. WSL2 showed both windows can finish without losing the foreign file or the directory created inside `DAY 34`. Installer gates were not weakened. D6.12 identity is `/var/lib/ugv-day38-d612`, token `user.ugv_d612`, intent `d612-v1`. D6.10 keeps `/var/lib/ugv-day37-d610` and `user.ugv_d610`.

## Future physical sinks

Do not replace `MockMotionSink` or `MockBrakeSink` in the next session. A later integration needs separate admission after POWER1, a passed 5-minute acceptance, a passed HOLD acceptance, Stage B admission, and the optical check. Until then VESC duty stays ±2% (`VESC_DUTY_LIMIT` 0.02), reverse stays blocked, and navigation and motion algorithms stay as they are. `real_output_enabled` stays false. No automatic mission start or resume.

## Permanent storage

`feature/ugv-day38-pi-storage-permanent-fix` at `ce4a337e74476d4b0eedebe3db9e03c45c4a7ffa`.

Report and tools, on that branch only: `DAY 38/PI-STORAGE-PERMANENT-SOLUTION.md`, `DAY 38/storage/git_snapshot.py`, `DAY 38/storage/stage_runtime.py`.

That work prepares a Git-free Pi layout and a sealed inbox for an already accepted package. It was not applied. The Pi was not modified, `.git` was not removed, and this branch was not merged into D6.12. Use it only after its own restore check and a separate operator admission. Do not run its SSH or upload commands while the Pi disk is full.

## Preserved refs

Leave these refs as they are. Do not combine them.

- `main` `da29dd7d69333b7055c2aa26d1040a291973d80e`
- `backup/ugv-day37-20261208-cursor` `ac95dd1191a29bbd26c7805cf558c71c0c8c2633`
- `feature/ugv-day37-stage-d610-final-fixes` `579595160013dd949bf25b52571f5873ee9bacd6`
- `feature/ugv-day38-stage-d611-independent-acceptance` `3bcf87dfc9eb06ecec4284e01a0e6cbc97dd3bbc`
- `feature/ugv-day38-production-motion-preparation` `d7e74565cebfe1eb8672ceb7e5cbaba8fcf58781`
- `feature/ugv-day38-pi-storage-permanent-fix` `ce4a337e74476d4b0eedebe3db9e03c45c4a7ffa`
- `feature/ugv-day38-local-codex-final` and `backup/ugv-day38-20261209-local-codex` `af7c6db1b5e5ffeb7c7f511f0fc038107ec70e7b`
- `feature/ugv-day37-main-integration` `b58c025f89b5b7453a05a734441d6294cd6058d4` (not merged)
