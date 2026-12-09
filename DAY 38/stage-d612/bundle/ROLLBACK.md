# Stage C/D rollback — D6.12

Live installation on the rover is blocked. Rollback uses the same gates as installation. It restores the Stage B bytes and removes files this package added when those files are the candidate bytes. It does not start a mission.

## Restored pins

- `app.py` `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b`
- staged `index.html` `84a60aca93bdf63a9fcd10b091540717568a4ff26c349ccf49a08913390dc8da`
- staged `hold_runner.py` `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- staged `static/app.js` `640c85a841cb97a24d138cca7f5a11b42c26175e204bac13afa464f55aea14bf`
- staged `static/brakes.js` `454ce5964ebf399c2042b38a440dab6acd7184eb7ad066cded840f476a4d9d99`

`disarm_control/engine.py` and `disarm_control/ledger_policy.py` are removed on rollback only at those manifest paths, because Stage B did not have them. A file that is not the installed candidate is refused before that removal. The inhibit marker and the dependency pins are not removed.

## Command

From the extracted bundle directory:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py rollback .
```

Do not start the units. Do not ARM, RELEASE, RESET, SET_MODE, or move. ExternalNav TX stays off.

## Automatic recovery

`UGV_INSTALLER_PROBE` is a test hook. It is not a gate bypass. Unset it for a real install.

- `after_open_before_token` — a workspace file exists with no token. Automatic reclaim does not delete it and exits with `Unconfirmed transaction state`.
- `mkdir_before_token` — a production directory exists with no token. Automatic reclaim does not remove it and exits with `Unconfirmed transaction state`.

A path or a name is not proof of ownership. `SIGKILL` is not a power-loss test.

## Manual recovery

Run this only after automatic rollback has stopped fail-closed, and only as root with the inhibit file present and the three units inactive:

```
sha256sum -c --strict SHA256SUMS
python3 bundle.py recover .
```

`recover` does not install, replace, or start anything. It loads the intent and reads each remaining object. A workspace file or a directory recorded as `absent` is kept when it has no matching token. The command appends a `preserved` line with the device and inode just observed. It then runs reclaim, which may delete only an object whose token and recorded inode still match. After that it checks:

- every preserved object is still present at the same device and inode
- no preserved object carries this transaction token
- every live target digest is unchanged
- the inhibit file is still present

If any check fails, the command raises and deletes nothing further. A foreign file is not removed because its inode was not recorded as a proven object. Repeating `recover` keeps the same preserved lines when the inode is unchanged.
