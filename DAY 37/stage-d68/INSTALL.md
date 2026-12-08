# Stage C/D installation

Live installation on the rover is blocked. This procedure is the sealed installer for a later window. It does not start a mission, open serial, or enable motion output.

## Required base

Accepted Stage B must already be installed. The installer refuses any other bytes.

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- every path in `DEPENDENCIES` inside `bundle.py`
- `recovery/start_hold_only.py` and `recovery/zzzz-day30-4e59f5a.conf` must match the files already installed by Stage B

Archive dependency, not modified by this package:

`ugv-stage-b-final-source-9f84da1.zip` `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`

## Gates that stay closed

The installer stops before replacing any file unless all of these are true:

- the process is root
- `/run/ugv-disarm-policy/inhibit` is present
- `ugv-hmi-auth.service`, `ugv-command-gateway.service`, and `ugv-hmi.service` are inactive
- `sha256sum -c --strict SHA256SUMS` succeeds
- every bundled original and candidate file matches `manifest.json`
- every live target matches the Stage B pin, and every new target is absent
- every dependency matches its pin

A wrong baseline or a changed payload raises before the first replacement. Do not remove these checks.

The operator page installed by this package does not show X, Y, or Yaw. Stage B rollback restores the previous page bytes, including the previous Yaw line. Internal pose and attitude values stay in the controller and are not part of this display change.

## Temporary files

`replace()` writes a `.day37-d68-` file in the parent of a controlled target and records that exact name in `.day37-d68-journal` before the rename. Install and rollback remove only journal entries whose names match that pattern and whose parents are controlled target directories. A similar name, a symlink, a path outside those directories, or a journal that is not this installer's is left in place and reported as `Unconfirmed temporary artifact`. The inhibit marker and Stage B dependencies are not removed. A killed install is not started again.

## Command

From the extracted bundle directory:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py install .
```

New directories are created at mode 0755 and take their owner from the existing `app.py` or `hold_runner.py` of that site. File bytes are written to a temporary name, fsynced, and renamed. Ownership follows that same reference file.

The installer does not start the units and does not call mission prepare or start.

## After a refusal

Fix nothing on the rover by hand. Restore the sealed package, or roll back with `ROLLBACK.md` if a previous attempt had already changed files. A second install is refused while any target still has the candidate bytes.

## Interrupted install

A replacement is one rename. If `bundle.py` raises after a rename, it puts the replaced files back and removes added files before it exits, checking the same root, inhibit, and inactive-unit gates again. If the process is killed, re-run `python3 bundle.py rollback .`. Temporary names start with `.day37-d64-`.
