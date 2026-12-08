# D6.8 targeted offline checks

These checks cover the two D6.6 blockers only. They do not replace the D6.5 runbook and they do not authorize a rover install.

Package: `DAY 37/stage-d68/ugv-stage-cd-d68.zip`

- size `122522`
- SHA256 `6c1ea25c3f83ef23863aaa8af8f27aca02a6434c20f167ea7e2d058af477dc0a`
- 26 targets, 12 Stage B dependencies
- Stage B pins unchanged: `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`, `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`, `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`

The sealed D6.4 archive stays `DAY 37/stage-d64/ugv-stage-cd-d64.zip`, 120569 bytes, `3c9660e53ea950ef63bdd2987f5b8bdb64f6f2f7122c09d42645340a9f1cbffc`.

Executed on 08.12.2026 in Ubuntu 24.04 under WSL2, work tree `/var/tmp/ugv-d68`, live roots `/opt/ugv-disarm/package` and `/var/lib/ugv-day30-4e59f5a/payload`. This was not the Codex namespace and not the Raspberry Pi. Private logs stay outside git.

## What changed

The operator page no longer has a Yaw line. A short script runs before the deferred telemetry script and ignores a missing `x`, `y`, or `yaw` node, so the existing telemetry script does not throw. Controller pose, ATTITUDE, and `yaw_deg` are not removed.

`replace()` still uses one temporary file beside the target. It now records that exact name in `.day37-d68-journal` before `rename`. Rollback deletes only a recorded `.day37-d68-` name with eight installer characters whose parent is a controlled target directory. A similar name, a symlink, or a journal path that leaves those directories is reported as `Unconfirmed temporary artifact` and is not deleted. The inhibit marker and the 12 dependencies are outside that rule. A killed install is not started again.

## Checks

1. Render the installed operator page with synthetic telemetry. Visible text has no X, Y, or Yaw. `querySelector` finds no `x`, `y`, or `yaw` node. STOP, brake, and CSRF markup remain. `hmi_mission.REJECTED_BODY` still contains `yaw`, and the pinned telemetry module still contains `ATTITUDE` and `yaw_deg`.
2. `python3 bundle.py install .` installs 26 targets whose digests match `manifest.json`. The 12 dependencies stay on their pins.
3. `python3 bundle.py rollback .` restores the three pins, removes the 23 added files, and leaves no `.day37-` name in either live root. A second rollback on that tree does the same.
4. `strace -f -e inject=rename:error=EIO:when=3 python3 bundle.py install .` restores the Stage B tree itself. The inventory has no temporary file.
5. On a fresh Stage B copy, `strace -f -e inject=rename:signal=KILL:when=3 python3 bundle.py install .` exits 137. One `.day37-d68-` file remains under `production_stop` and is named in the journal. `python3 bundle.py rollback .` restores all 38 controlled states and the inventory, including hidden names, has no temporary file.
6. On a separate seeded tree, foreign `.day37-d64-foreign` and `.day37-d68-similar` files, a symlink to a file outside the root, and a journal line containing `..` are not deleted. Rollback exits with `Unconfirmed temporary artifact`. The inhibit marker and dependency digests stay. A second rollback does not delete them. A clean tree can be rolled back twice.
7. Wrong baseline, damaged payload, missing inhibit, an active stub unit, and a non-root caller all reject installation before the first replacement.

LIVE INSTALLATION and LIVE MISSION stay blocked.
