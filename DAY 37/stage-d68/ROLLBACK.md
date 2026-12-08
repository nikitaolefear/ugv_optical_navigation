# Stage C/D rollback

Live installation on the rover is blocked. Rollback uses the same gates as installation. It restores the Stage B bytes and removes files this package added.

## Restored pins

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`

Files that Stage B did not have are deleted. Empty directories created for them are removed. Stage B files that this package does not replace are left in place and must still match `DEPENDENCIES`.

## Gates

Rollback stops unless the process is root, `/run/ugv-disarm-policy/inhibit` is present, and the three units are inactive. The bundle must pass `sha256sum -c --strict`. Each live target must be the candidate written by this package, or already be the Stage B pin. Any other bytes are refused.

## Command

From the extracted bundle directory:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py rollback .
```

Do not start the units as part of this procedure. Do not ARM, RELEASE, RESET, SET_MODE, or move. ExternalNav TX stays off.

## Check

After rollback, the three pins above must match the live files. The runtime modules under `DAY 34`, `DAY 35`, `DAY 36`, `DAY 37`, and `pose_transform_2d.py` on both the frontend and owner roots must be absent. `mission_section.html` and `mission_hmi.js` must be absent.

If rollback raises, do not copy files by hand. The sealed `original/` tree is the only restore source.

Rollback also removes temporary files recorded by this installer. It deletes a recorded file only when the journal header is `day37-d68-v1`, the name is `.day37-d68-` plus eight installer characters, and the parent is one of the controlled target directories. It does not follow symlinks, does not walk the tree by wildcard, and does not delete the inhibit marker or a Stage B dependency. An unconfirmed `.day37-d64-` or `.day37-d68-` name remains and rollback stops with `Unconfirmed temporary artifact`. Running rollback again after a clean rollback does not install or replace files.
