# Stage C/D rollback

Live installation on the rover is blocked. Rollback uses the same gates as installation. It restores the Stage B bytes and removes files this package added. It does not start a mission and it does not start the installation again.

## Restored pins

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- staged `static/app.js` `640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf`
- staged `static/brakes.js` `454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99`

Files that Stage B did not have, including `static/disarm.js`, are deleted only at their manifest paths. Empty directories are removed only when this transaction recorded them and the token plus inode still match. Directories that already existed are left in place. The inhibit marker and the dependency pins are not removed.

## Gates

Rollback stops unless the process is root, `/run/ugv-disarm-policy/inhibit` is present, and the three units are inactive. The bundle must pass `sha256sum -c --strict`. Each live target must be the candidate written by this package, or already be the Stage B pin. Any other bytes are refused. These checks happen before the workspace is used to change a production file.

## Command

From the extracted bundle directory:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py rollback .
```

Do not start the units as part of this procedure. Do not ARM, RELEASE, RESET, SET_MODE, or move. ExternalNav TX stays off.

## Check

After rollback, the five pins above must match the live files. The runtime modules under `DAY 34`, `DAY 35`, `DAY 36`, `DAY 37`, and `pose_transform_2d.py` on both the frontend and owner roots must be absent. `mission_section.html`, `mission_hmi.js`, and `disarm.js` must be absent.

If rollback raises, do not copy files by hand. The sealed `original/` tree is the only restore source. Running rollback again after a clean rollback does not install or replace files. A workspace file or directory whose token or inode does not match the intent is left in place and rollback stops.

## Recovery matrix

`UGV_INSTALLER_PROBE` is a test hook in this bundle. It is not a gate bypass. Unset it for a real install. The points below were the designed interruption points. An acceptance log has to say which of them were actually killed.

- `before_workspace` — no workspace and no production change
- `after_workspace` — workspace exists, production unchanged
- `after_intent` — intent header is durable, production unchanged
- `before_temp` — name reserved, file not created
- `after_open_before_token` — file exists without a token; recovery must not delete it
- `after_temp` — token and inode recorded; recovery may delete that workspace file
- `during_write` — partial workspace file, same identity rule
- `before_rename` — ready record fsynced, file still in the workspace
- `after_rename` — file is in the production tree; rollback restores the manifest path
- `mkdir_before_token` — directory exists without a token; recovery must not remove it
- `during_mkdir` — directory token and inode recorded; an empty directory may be removed
- `during_rollback` and `rollback_mid` — rollback interrupted, then run again
- `during_reclaim` and `reclaim_directories` — cleanup interrupted, then run again

A path, a similar name, or a text record is not proof that this installer created a file. `SIGKILL` does not prove that a power loss was tested.
