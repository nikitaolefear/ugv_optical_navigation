# D6.12 offline acceptance

Live installation and live mission stay blocked. Run this on an isolated Linux tree. Do not use the rover, Pixhawk, or a physical brake.

The sealed input is `ugv-stage-cd-d612.zip`. Do not replace the D6.4, D6.8, or D6.10 archives.

## Transaction

`/var/lib/ugv-day38-d612` is the transaction workspace. It is root-owned, mode `0700`, and outside both production roots. Cleanup deletes a file or an empty directory only when `user.ugv_d612` and the recorded device and inode still match.

## What to run

1. Seed the exact Stage B pins and dependencies. `engine.py` must be absent before install.
2. Start the installed `app.py` factory as an unprivileged user with the installed `disarm_control.engine`, not a substitute module.
3. Attach the existing Owner runtime with `attach_existing_owner_runtime`, then call `create_app()` without passing `mission_desk`. `GET /api/mission/status` must be authorized and must use that same runtime. Do not call prepare or start.
4. Exercise DISARM with a mock gateway: `QUEUED`/`UNKNOWN`, the same `request_id` on `GET /api/pixhawk/disarm/<request_id>`, and a failed fetch. The page must not report a confirmed DISARM from `QUEUED` or from a network error, and it must not POST again.
5. Check fresh, stale, and recovered telemetry under the existing CSP.
6. Kill install at `after_open_before_token` and at `mkdir_before_token`. Automatic rollback must exit non-zero and keep the unproven object and any foreign file. `python3 bundle.py recover .` must exit zero, keep those objects at the same inode, and leave the target digests unchanged.
7. On a fresh seed, install and roll back. Gates, auth, CSRF, and mock-only outputs stay as they are.

`SIGKILL` is not a power-loss test. An HTTP response is not proof that a physical brake moved.
