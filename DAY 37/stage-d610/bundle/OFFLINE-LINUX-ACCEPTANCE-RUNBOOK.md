# D6.10 offline acceptance

Live installation and live mission stay blocked. Run this on an isolated Linux tree. Do not use the rover, Pixhawk, or a physical brake.

The sealed inputs are `ugv-stage-cd-d610.zip` and the Stage B archive `ugv-stage-b-final-source-9f84da1.zip` (`cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`, 147639 bytes). Do not replace the D6.4 or D6.8 archives.

## Transaction

`/var/lib/ugv-day37-d610` is the only transaction workspace. It is root-owned, mode `0700`, and outside `/opt/ugv-disarm/package` and `/var/lib/ugv-day30-4e59f5a/payload`. The intent file is fsynced before the first production change. Temporary files are created only in that workspace, with `user.ugv_d610` set to the transaction token. Cleanup deletes a file or an empty directory only when that token and the recorded device and inode still match. A second process that loses `flock` stops without writing a target.

The threat model is crash, `SIGKILL`, `EIO`, a forged journal path, symlink and path escapes, and two installer processes. It is not a defense against a root user who can write the workspace.

## What to run

1. Seed the exact Stage B pins, the twelve dependencies, and the two recovery files. `app.js` and `brakes.js` are now targets, so their Stage B bytes must be present. `disarm.js` must be absent. Keep the three units inactive and the inhibit file in place.
2. Confirm every gate rejects a wrong baseline, a damaged payload, a missing inhibit, an active unit, and a non-root caller before the production inventory changes.
3. Install, compare the full inventory, permissions, and pins, then roll back and compare again.
4. On a fresh seed, inject `EIO` on the third `rename`. The inventory must match the seed, with no extra temporary file and no empty directory left by the transaction.
5. Kill the process at each probe in `ROLLBACK.md` that the run actually reaches. Record the probe name, exit code, and whether recovery restored the seed or stopped fail-closed. Do not mark an untested probe as passed. Also run `strace -f -e inject=rename:signal=KILL:when=3 python3 bundle.py install .` and the early window `after_open_before_token`.
6. Keep a foreign file, a similar name, a symlink, a path escape, a corrupt intent, an intent line without a final newline, and a pre-existing directory. None of those may be deleted. Run two installers together and confirm the loser does not write a target.
7. Serve the installed Flask application, with its real CSP header, to a browser. Use a synthetic telemetry source and a mock command API. Confirm fresh, stale, and recovered telemetry, and STOP, APPLY, RELEASE, and DISARM against that mock only. Confirm unauthorized and bad CSRF requests are rejected, and that an inhibited brake or DISARM state does not send a successful command. Record JavaScript errors, CSP violations, and missing static assets.

`SIGKILL` is not a power-loss test. An HTTP response is not proof that a physical brake moved.
