# DAY 38 — Daily report final append

Date: 09.12.2026.
Paste under the DAY 38 notes. This checkpoint is not a production release and is not on `main`.

## D6.12 startup completion

- Candidate `a18bb6037dfaa5da47cf3d584898c4f507de5b70` on `feature/ugv-day38-stage-d612-startup-completion`.
- Package `DAY 38/stage-d612/ugv-stage-cd-d612.zip`, SHA256 `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b`, 163058 bytes.
- Targeted WSL2 acceptance PASS. Independent acceptance PENDING.
- The missing `disarm_control.engine` is the existing git blob SHA256 `fd0ff128852f509ff7b12310887fbfe49dabd094d6a4f5650e53d7ee244920ee`, with `ledger_policy.py` SHA256 `4e84131ef9c0bbafcfe99859da6a3b59f28b47d95d9bd93af4bcf2b6b41bb33e`.
- Mission status is registered from the standard `create_app` when one OwnerRuntime is already published. Mission stays inactive. Outputs stay mock.
- DISARM shows QUEUED and UNKNOWN as unconfirmed, rechecks by GET with the same request id, and shows a network failure as UNKNOWN. Stage A equivalence is UNCONFIRMED.
- Early SIGKILL windows stay fail-closed until `python3 bundle.py recover .`. That recovery kept the foreign file and directory in the WSL2 run.

## Left for DAY 39

Independent acceptance of this candidate is the first task. Do not repeat the old audit and do not contact the Pi.

Still open: POWER1, 5-minute acceptance, HOLD acceptance, Stage B live installation, physical optical check, physical brakes, and production velocity. Physical sinks stay mock. VESC ±2% and reverse block stay as they are.

Permanent storage remains the separate ref `feature/ugv-day38-pi-storage-permanent-fix` at `ce4a337e74476d4b0eedebe3db9e03c45c4a7ffa`. It was not applied.

## Safety

Raspberry Pi modified: NO. Pixhawk modified: NO. LIVE INSTALLATION: BLOCKED. LIVE MISSION: BLOCKED.
