# D6.13 offline acceptance

Live installation and live motion stay blocked. Do not use the rover, Pixhawk, SSH, or a physical brake.

Sealed input: `DAY 41/stage-d613/ugv-stage-cd-d613.zip`.

## Package

1. Check `PACKAGE-SHA256.txt` against the zip.
2. Extract the zip and run `sha256sum -c --strict SHA256SUMS`.
3. Confirm Stage B archive SHA-256 `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`.
4. Confirm owner IPC SHA-256 `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`.

## Startup and mission desk

Use the dependency versions in `DEPENDENCY-MANIFEST.json`. Do not substitute mock modules for Flask, the frontend IPC client, the gateway, or the owner IPC server.

1. Run the clean startup command in `clean_startup.sh`.
2. Run `startup_check.py`. Authorized `GET /api/mission/status` must return 200, `runtime=owner`, and `start_allowed=false`.
3. Run `test_mission_desk_ipc.py` on Linux.

## Motion

From `DAY 39/first-linear`:

```
python -m unittest -v test_first_linear.py test_d613_regression.py
```

Replay the independent sequences with `reproduce_independent.py`. After the fix, STOP with REVERSE, stale pose, permission loss, and missing admission must stay at duty 0. An existing waypoint `[4.0]` must be rejected and left unchanged. `brake_physical=UNKNOWN` must leave duty 0.

## Installer

Run `isolated_install.sh` for `install`, `after_open_before_token`, and `mkdir_before_token` only inside an isolated root. Do not install onto the rover.

## Limits

Mock duty is not production motion. Real traction transport remains unresolved. gunicorn is not present in the local acceptance environment.
