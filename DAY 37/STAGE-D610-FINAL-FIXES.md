# DAY 37 — D6.10 final fixes

Independent D6.9 re-acceptance remains pending. This package does not merge to main and does not change `feature/ugv-day37-main-integration`.

## Base

- Main: `da29dd7d69333b7055c2aa26d1040a291973d80e`
- Accepted Stage B: `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`
- D6.9 report: `42a388957d6b4de6b8676f6f405207011de0f5ab`
- Previous candidate, rejected by D6.9: `886910f4fbf532d1d872f678575effe25be4257b`
- D6.4 archive unchanged: 120569 bytes, `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`
- D6.8 archive unchanged: 122522 bytes, `6c1ea25c3f83ef23863aaa8af8f27aca02a6434c20f167ea7e2d058af477dc0a`

## Fixes

The operator page no longer contains an inline script. Missing `x`, `y`, and `yaw` nodes are skipped by `/static/app.js`. Connection, arm state, flight mode, and voltage still use the existing elements. Fresh and stale rules are unchanged. The CSP header is unchanged.

`brakes.js` inserts status lines on `#brake-panel` when the reference node is nested. The two inline style elements were removed so the existing `default-src 'self'` policy is not asked to allow inline CSS. Brake request bodies are unchanged.

`disarm.js` was referenced by the Stage B page and was absent from the Stage B archive, the private baseline, and this tree. The new file posts `{request_id}` to the existing `/api/pixhawk/disarm` route. It does not add ARM or force.

The installer creates `/var/lib/ugv-day37-d610` (mode 0700, root-owned, same filesystem, outside both production roots) and an exclusive lock before it changes a production path. The intent is fsynced first. A temporary file is created only in that workspace, after its name is reserved, and is marked with `user.ugv_d610` plus its device and inode before `rename`. Cleanup deletes a workspace file or an empty directory only when that token and inode still match. A path in a journal is not authority to delete a production file. Gates still run before the workspace is used.

This covers crash, SIGKILL, EIO, a forged path, a symlink, and a second installer. It does not stop a root user who can write the workspace or replace the installer.

## Counts

29 targets and 11 dependencies. The previous package had 26 targets and 12 dependencies.

- `static/app.js` is now a replacement. Stage B pin `640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf`.
- `static/brakes.js` moved from dependencies to targets. Pin `454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99`.
- `static/disarm.js` is new. Stage B had no bytes to pin.
- The other 11 dependency pins are unchanged.

## Package

`DAY 37/stage-d610/ugv-stage-cd-d610.zip`

- Size: 147982
- SHA256: `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446`

## Isolated WSL results

Ubuntu 24.04, root, `/var/tmp` seed, no rover and no serial device. `prep-pins-ok 40`.

Install and rollback restored the full file and directory inventory. A second rollback exited 0. EIO on the third `rename` exited 1 and the inventory, including directories, matched the seed. No temporary name remained in the production trees.

SIGKILL probes `before_workspace`, `after_workspace`, `after_intent`, `before_temp`, `after_temp`, `during_write`, `before_rename`, `after_rename`, `during_mkdir`, `during_reclaim`, `reclaim_directories`, `during_rollback`, and `rollback_mid` exited -9. The following rollback exited 0 and the inventory matched the seed. `strace` `rename` kill on the third rename did the same.

`after_open_before_token` exited -9. Recovery exited 1 with `Unconfirmed transaction state` and did not delete the workspace file. The production inventory matched the seed.

`mkdir_before_token` exited -9. Recovery exited 1 and left `/opt/ugv-disarm/package/DAY 34` (mode 755). No file bytes changed. The directory has no token, so it is not removed.

A foreign file, a similar name, a symlink to a file outside the tree, a pre-existing directory, a forged production journal, a forged intent, a corrupt intent, and a traversal line were preserved. Two installers overlapped on the lock. The loser stopped with `Another installer holds the transaction lock`. The winner completed and rollback restored the seed.

Wrong baseline, damaged payload, missing inhibit, active `ugv-hmi`, and non-root all exited non-zero before the workspace existed.

The installed modules imported. `VESC_DUTY_LIMIT` is 0.02. `yaw` remains in `REJECTED_BODY`. `reverse_admitted` stayed false. Mock motion and brake sinks were constructed. Nothing was armed and no unit was started.

## Installed HMI

The Flask app from the installed tree served `Content-Security-Policy: default-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`. The process was not root. Commands went to the in-process simulator and to `127.0.0.1:8084`, not to hardware.

Fresh telemetry showed SYNTHETIC, DISARMED, HOLD, and 12.50 V. There was no yaw node and the value 17.5 was not displayed. Withholding telemetry showed STALE and `Застаріло`. Restoring it returned SYNTHETIC and 12.50 V.

STOP, APPLY, RELEASE, and DISARM were accepted by the mock. Unauthorized DISARM returned 401. A wrong CSRF token returned 403. An observer page has no active DISARM button and the POST returned 403. With the brake mock inhibited, both brake buttons were disabled and a forced RELEASE returned 409 `BRAKE_RELEASE_INHIBITED`.

`style.css`, `account.js`, `app.js`, `brakes.js`, `disarm.js`, and `mission_hmi.js` returned 200. No JavaScript error or CSP violation was observed during the command, stale, recovery, and inhibit sequence. The mission status route returned 404 because this stand does not attach a mission desk. The mission panel shows the existing offline text.

`disarm_control/engine.py` is not in the baseline dump. The stand supplies `UUID` and `finite` so the installed app can import them. That file is not in the package.

## Not tested

Power loss, a partial `write` syscall beyond the one-byte probe boundary, and every intermediate `fsync` were not killed. SIGKILL does not prove a power loss. An HTTP 202 does not prove a physical brake moved.

## Limits that stay

Raspberry Pi modified: NO. Pixhawk modified: NO. LIVE INSTALLATION: BLOCKED. LIVE MISSION: BLOCKED. Physical brakes UNKNOWN. Production velocity UNCONFIRMED. Reverse blocked. POWER1 PENDING.
