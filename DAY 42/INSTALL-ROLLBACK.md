# DAY 42 — first-motion installer and rollback

Offline only. Do not run this on the Pi in this task.

## Pins

- Live Stage B `hold_runner.py` SHA256 `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`
- Original copy: `DAY 42/package/original/hold_runner.py`
- Candidate copy: `DAY 42/package/candidate/hold_runner.py`
- Installer: `DAY 42/install_first_motion.py`

The candidate adds `--first-motion-traction`. The flag is off unless a later admission starts Owner with it. The installer does not change the HOLD-only drop-in, inhibit, ARM, RELEASE, or FC Lua.

## Offline install

```text
python "DAY 42/install_first_motion.py" install --target-root <offline-root> --hold-runner <offline-root>/hold_runner.py
```

The installer refuses any `hold_runner.py` whose SHA is not the Stage B pin. It writes a backup, copies the DAY42 modules, and replaces only the offline `hold_runner.py`.

## Offline rollback

```text
python "DAY 42/install_first_motion.py" rollback --target-root <offline-root> --hold-runner <offline-root>/hold_runner.py
```

Rollback restores the Stage B SHA and removes the offline payload. Inhibit stays.

## Later live sequence, not executed

1. Separate install admission. HOLD/DISARMED, STOP latched, inhibit active, C/D isolated, both brakes clamped, STOP in reach.
2. Confirm live `hold_runner.py` SHA is the Stage B pin.
3. Backup the live file outside the payload directory.
4. Install modules to `/var/lib/ugv-day42-first-motion` and the candidate `hold_runner.py`.
5. Do not add `--first-motion-traction` in that window.
6. Restart the existing HOLD-only Owner. Confirm HOLD/DISARMED, STOP, inhibit, movement blocked, PWM 999/999, ExternalNav TX off.
7. Rollback if the SHA, sole serial owner, or HOLD protections fail.
8. Later separate admissions: SD inventory, physical brakes, Lua deploy, traction flag, optical 2 m, first motion.
