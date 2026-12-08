# Stage C/D installation

Live installation on the rover is blocked. This procedure is the sealed installer for a later window. It does not start a mission, open serial, or enable motion output, and it does not restart an installation after a crash.

## Required base

Accepted Stage B must already be installed. The installer refuses any other bytes.

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- staged `static/app.js` `640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf`
- staged `static/brakes.js` `454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99`
- every path in `DEPENDENCIES` inside `bundle.py`
- `recovery/start_hold_only.py` and `recovery/zzzz-day30-4e59f5a.conf` must match the files already installed by Stage B

`static/disarm.js` is absent from the accepted Stage B archive and from the private baseline. The operator page already requests it. This package adds that one file. It posts `{request_id}` to the existing `/api/pixhawk/disarm` route. It does not add ARM or force.

Archive dependency, not modified by this package:

`ugv-stage-b-final-source-9f84da1.zip` `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`

## Gates that stay closed

The installer stops before creating its workspace, and before changing either production tree, unless all of these are true:

- the process is root
- `/run/ugv-disarm-policy/inhibit` is a regular file
- `ugv-hmi-auth.service`, `ugv-command-gateway.service`, and `ugv-hmi.service` are inactive
- `sha256sum -c --strict SHA256SUMS` succeeds
- every bundled original and candidate file matches `manifest.json`
- every live target matches the Stage B pin, and every new target is absent
- every dependency matches its pin
- the two recovery files match this bundle

A wrong baseline, a changed payload, a missing inhibit marker, an active unit, or a non-root caller raises before the first production change. Do not remove these checks.

The operator page installed by this package does not show X, Y, or Yaw. Stage B rollback restores the previous page bytes, including the previous Yaw line. Internal pose, attitude, and `yaw_deg` stay in the controller. The page script is `/static/app.js`. The CSP header is unchanged: `default-src 'self'` with no `unsafe-inline` and no `unsafe-eval`.

## Transaction

The transaction workspace is `/var/lib/ugv-day37-d610`, mode `0700`, root-owned, and on the same filesystem as both production roots. It is not inside those roots. A second installer that cannot take `flock` on `installer.lock` stops before it writes a target.

The intent file is created and fsynced before any production directory or file is created. Each new directory is recorded as absent before `mkdir`, then marked with `user.ugv_d610` and its device and inode. Each temporary file is reserved by name in that workspace before `open`, then marked with the same token and inode before it is published with `rename`. A production path is never removed only because a journal names it. Cleanup removes a workspace file or an empty directory only when the token and the recorded inode still match. Anything else stays and recovery stops.

This limits crash, `SIGKILL`, `EIO`, a forged path, a symlink, and a second installer. It does not limit a root user who can already write the workspace or replace this program.

## Command

From the extracted bundle directory, as root, with the inhibit file present and the three units inactive:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py install .
```

Do not start the units as part of this procedure. Do not ARM, RELEASE, RESET, SET_MODE, or move. ExternalNav TX stays off.
