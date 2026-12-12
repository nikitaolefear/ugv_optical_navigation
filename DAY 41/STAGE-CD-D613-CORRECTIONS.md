# DAY41 | Stage C/D D6.13 targeted corrections

D6.13 is an offline correction candidate for the independent D6.12 acceptance failure. Live installation is NO. Live motion is BLOCKED.

Base candidate: `a18bb6037dfaa5da47cf3d584898c4f507de5b70`.
Independent report: `ec5fccda2db02851d5e3beb0693c66c4d85bd962`, `DAY 41/STAGE-CD-D612-INDEPENDENT-ACCEPTANCE.md`.
Worktree: `C:\Users\user\UGV-Day30\day41-stage-d613`.
Branch: `feature/ugv-day41-stage-d613-targeted-fixes`.

The WEB MANUAL candidate and the CURSOR №2 worktree were not included.

## Stage C/D fixes

### Mission desk

The HMI and the Owner are separate processes. D6.13 keeps one Owner. When no in-process runtime is published, `create_app()` binds `RemoteMissionDesk` to the existing disarm client. That client sends `MISSION_STATUS` through the command gateway to the Owner socket.

Frontend `ipc.py` and `gateway.py` now carry `MISSION_STATUS`. Owner IPC stays the Stage B pin `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`. `hold_runner.py` registers runtime status on that socket when the dynamic mission profile is absent. Mission start stays blocked.

Authorized isolated check:

- anonymous `GET /api/mission/status`: 401
- login: 303
- authorized `GET /api/mission/status`: 200
- `runtime=owner`, `start_allowed=false`, `auto_resume=false`, `real_launch=false`

The Linux IPC test used the real frontend client, the candidate gateway class, and the pinned owner IPC server. The `hold_runner` process itself was not started. The status reply used the same fields that `hold_runner` now publishes.

### Production dependencies and clean startup

All 11 Stage B dependency pins named by the independent report were located and hashed. See `DAY 41/stage-d613/DEPENDENCY-MANIFEST.json`.

Clean startup used the existing venv packages through WSL:

- Flask 3.1.3
- Werkzeug 3.1.9
- pymavlink 2.4.50

`env -i` `python3 -IB` `create_app()` succeeded and registered `/api/mission/status`.

gunicorn is absent. WSL system Flask 3.0.2 was not used, because it is below `Flask>=3.1,<4`.

## First linear motion fixes

These changes are separate from the Stage C/D zip. They are in `DAY 39/first-linear/production_motion.py`.

The original adapter from `47d09d792ad37b8b408876cb588a0d55b9eb4009` reproduced the independent sequences as `0.02 → 0 → 0.02`. The fixed adapter returned:

- STOP with REVERSE: `0.02 → 0 → 0`
- stale pose during a reverse request: `0.02 → 0 → 0`
- permission loss and recovery: `0.02 → 0 → 0`
- missing admission and return: `0.02 → 0 → 0`
- existing waypoint `[4.0]`: rejected, route left `[4.0]`, duty `0`
- `brake_physical=UNKNOWN`: duty `0`, reason `BRAKE_READINESS`

STOP closes the mission. REVERSE cannot cancel STOP. Restored permission does not resume the mission. A new adapter can start only with a new admission. UNKNOWN brake readiness blocks motion. PWM is not accepted as physical brake proof. Duty limit stays ±0.02. Real output stays refused. `published_bytes` stays 0.

## Tests actually run

- Original 14 tests: 14/14 OK.
- Required regression tests: 4/4 OK.
- Mission desk IPC: OK on WSL.
- Clean startup: OK.
- DISARM component script: one POST, one GET with the same id, recheck did not POST again, POST and GET failures stayed UNKNOWN.
- Isolated install and rollback: OK.
- Journal recovery for `after_open_before_token` and `mkdir_before_token`: recover exited 0 and kept the unproven inode, the foreign file, and the target digests.
- Stage B archive hash and owner IPC pin: matched.

## Not run

- Flask DISARM lifecycle. The available `access_control.py` has no `pixhawk.disarm` permission, so an authorized HMI DISARM POST was not executed.
- Browser CSP and fresh, stale, and recovered telemetry.
- `hold_runner` process start.
- Live Pi installation, FC access, ARM, brake release, or real traction.

## Package

- Zip: `DAY 41/stage-d613/ugv-stage-cd-d613.zip`
- Size: 177329
- SHA-256: `31449ffd2e058ba223bf57680d6a4311ad3c50117864acaa6e02d07766e30c2a`
- Targets: 35
- Dependencies left unchanged by the installer: 9
- Transaction workspace: `/var/lib/ugv-day41-d613`
- Intent: `d613-v1`
- Token attribute: `user.ugv_d613`

D6.12 zip SHA-256 stayed `9f96fdff0fa766a8e8274e176b82cc49929f429a907904ad875187d63d010e2b`.

## Remaining blockers

- Real traction transport is unresolved.
- Production motion is not ready.
- gunicorn is missing from the local environment.
- Flask DISARM authorization was not completed with the available access helper.
- Live installation remains forbidden.

D6.13 is ready for independent acceptance. It is not ready for live installation.
