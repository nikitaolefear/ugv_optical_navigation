# DAY 38 — Cursor final report

Date: 09.12.2026.

This is a development checkpoint. It is not an accepted production release and it is not merged to `main`.

## Result

D6.12 startup completion is committed and pushed. Targeted WSL2 acceptance passed. Independent acceptance was not run and stays PENDING.

| Item | Value |
|---|---|
| D6.12 candidate | `a18bb6037dfaa5da47cf3d584898c4f507de5b70` |
| Branch | `feature/ugv-day38-stage-d612-startup-completion` |
| Package | `DAY 38/stage-d612/ugv-stage-cd-d612.zip` |
| Package SHA256 | `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b` |
| Package size | 163058 bytes |
| Report | `DAY 38/STAGE-D612-STARTUP-COMPLETION.md` |
| Targeted acceptance | PASS (WSL2, 12/12) |
| Independent acceptance | PENDING |

The sealed D6.10 zip is unchanged: size 147982, SHA256 `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446`.

## FIX results

1. Production startup. The installed tree imports the git engine from `0783e1ff376c2b4dcc3fb4061aeecc60c79cee0c`, SHA256 `fd0ff128852f509ff7b12310887fbfe49dabd094d6a4f5650e53d7ee244920ee`, together with `ledger_policy.py` SHA256 `4e84131ef9c0bbafcfe99859da6a3b59f28b47d95d9bd93af4bcf2b6b41bb33e`. Unprivileged uid 65534 started the installed app. No replacement engine was written.
2. MissionBackend / HMI. `create_app` binds one already published OwnerRuntime. The mission status route answered 401 anonymously and 200 for an operator, with the mission inactive and start blocked. No second Owner and no second MAVLink connection were added.
3. DISARM lifecycle. QUEUED, UNKNOWN, and other non-terminal states stay unconfirmed. Recheck uses the existing GET and the same `request_id`. A failed fetch is shown as UNKNOWN and does not POST again. Stage A file `1480f63393e9a5c26d7a3a11e9e2a2f5348387ca760d04bf057105c7b4ce531c` was not local, so equivalence is UNCONFIRMED.
4. Early interruption recovery. Automatic rollback of `after_open_before_token` and `mkdir_before_token` still exits 1. `python3 bundle.py recover .` records device and inode, then finished both windows without deleting the foreign file or the foreign directory. Manual recovery is required for those windows.

## Unchanged control points

- D6.10 candidate `579595160013dd949bf25b52571f5873ee9bacd6`
- D6.11 independent FAIL `3bcf87dfc9eb06ecec4284e01a0e6cbc97dd3bbc`
- Production motion preparation `d7e74565cebfe1eb8672ceb7e5cbaba8fcf58781`
- Permanent storage solution `ce4a337e74476d4b0eedebe3db9e03c45c4a7ffa`
- DAY37 backup `ac95dd1191a29bbd26c7805cf558c71c0c8c2633`
- Main `da29dd7d69333b7055c2aa26d1040a291973d80e`

## Constraints held

Raspberry Pi modified: NO. Pixhawk modified: NO. No Git operation was run on the Pi. Real motion outputs: NO. Optical navigation unchanged. VESC duty ±2% unchanged. Reverse blocked. Physical brakes UNKNOWN. Production velocity UNCONFIRMED. POWER1 PENDING. LIVE INSTALLATION BLOCKED. LIVE MISSION BLOCKED.

Private logs, credentials, and Pi backups were not added to GitHub. Untracked DAY 30 scratch files in the offline-acceptance worktree stay on that disk and were not committed.
