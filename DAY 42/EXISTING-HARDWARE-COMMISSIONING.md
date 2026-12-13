# DAY 42 — existing hardware commissioning

Owner decision: no new parts. No card reader, no write-blocker, no brake
position sensors. Use the UGV as it stands.

Baseline: `287013399e0c12130be8ea161fa63f791f87d2a1` on
`feature/ugv-day42-first-motion-completion`. Traction 43/43 and DAY42
integration 13/13 were not re-run except where this branch changed the
candidate `hold_runner.py` lock check.

This work is offline. It does not install on the Pi, ARM, move, RELEASE,
bypass a safety gate, or merge `main`.

## Lua identity solution

Pixhawk + Rover 4.7.2 already expose read-only MAVFTP:

| Opcode | Name | Use |
| --- | --- | --- |
| 3 | ListDirectory | Names MAVFTP actually returns under `/APM/scripts` and `/APM/scripts/modules` |
| 4 | OpenFileRO | Open a known path |
| 5 | ReadFile | Bytes of that path |
| 14 | CalcFileCRC32 | Cross-check the GET (ACK CRC or NAK unknown) |
| 1 | TerminateSession | Close the read session |

Procedure, HOLD/DISARMED, exclusive serial, no writes:

1. Confirm `AUTOPILOT_VERSION` is Rover 4.7.2 and capability `0x20` (FTP).
2. List `/APM/scripts` and `/APM/scripts/modules`. Extra `*.lua` in those
   listings fails known identity. Missing any of the three WEB MANUAL files
   fails known identity.
3. GET + SHA256 the three known files. Optional CRC32 must match the GET
   bytes. Hashes:

   - `/APM/scripts/ugv_brake.lua` `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7`
   - `/APM/scripts/modules/rc_arbiter.lua` `21aec458769b7baef3f9c590d44d53889a2f62042d4d83c3c2f3b5ce7e598946`
   - `/APM/scripts/modules/web_manual_command.lua` `727be38fabaece13c3b20284f3e83cd71a0594cd0b226c8a735849825183147d`

4. Record the result as `LISTED_KNOWN_IDENTITY_PASS` or
   `LISTED_KNOWN_IDENTITY_FAIL`.

`SCR_LD_CHECKSUM` is a required-value parameter. `UGVB_PROFILE` STATUSTEXT
is a runtime branch. Neither is a live executable inventory.

Evaluator: `DAY 42/commissioning/lua_known_identity.py`. It reuses the DAY 41
listing/identity split. It never returns executable inventory PASS.

## Executable inventory limitations

Rover 4.7.2 `load_all_scripts_in_dir` autoloads every non-hidden `*.lua` in
`/APM/scripts`. MAVFTP `gen_dir_entry` omits packed records ≥ 239 bytes
(names about 226–255 bytes). Those names still autoload. Listed extra-Lua
absence is not proof that omitted names are absent.

Without physically removing the SD card (and the owner will not add a
reader or write-blocker), complete executable inventory stays `UNPROVABLE`.
A known-three GET must not be reported as inventory PASS.

## Existing brake hardware solution

Left/right mechanisms: SERVO5/6 functions 94/95, APPLY 999, RELEASE 2000.
GPIO17 is the front STOP bumper, not a brake-position sensor. PWM, ACK,
elapsed time, and software variables are not physical proof.

Safe use of the existing calipers, without sensors:

- Keep both sides APPLY.
- Keep VESC C/D isolated.
- Keep DISARMED, STOP latched, inhibit present.
- An operator at the vehicle looks at left and right mechanisms and
  re-confirms APPLY. That look is valid for 350 ms of operator attention
  freshness, matching the existing Owner KEEP lease. When it expires the
  sighting is stale. The lease is not a mechanism timer and does not prove
  the calipers stayed clamped.
- One confirmation at the start of a shift is not continuous physical
  control. Software will not treat it as such.
- RELEASE and motion stay blocked. A fresh `RELEASED` look does not unlock
  either.

Evaluator: `DAY 42/commissioning/supervised_brake.py`.

## Available supervised operating modes

- `HOLD_APPLY_TRACTION_ISOLATED` — current production posture. Operator
  watches L/R APPLY. Traction locked. No motion.
- `WEB_MANUAL_UNPOWERED_REPOSITION` — existing WEB MANUAL profile with
  traction 0, VESC isolated, operator KEEP. Unpowered handling only.
- `DAY42_PACKAGE_TRACTION_OFF_INSTALL` — offline (this branch) and later
  live install of the accepted DAY42 package with traction locked.
- `LISTED_KNOWN_LUA_IDENTITY_CHECK` — MAVFTP GET/CRC of the three known
  scripts. Partial. Not inventory.

## Unsupported operating modes

- `SUPERVISED_MOTION` — eyes on the vehicle are not continuous L/R position
  control.
- `TRACTION_ENABLED` / `--first-motion-traction` while `TRACTION.lock` exists.
- `UNSUPERVISED_RELEASE`
- `CONTINUOUS_BRAKE_CONTROL_WITHOUT_SENSORS`
- `COMPLETE_EXECUTABLE_LUA_INVENTORY`
- `FIRST_MOTION_HOME_2M`
- `SD_CARD_REMOVAL_INVENTORY` (no reader)

## Completed implementation

- `DAY 42/commissioning/lua_known_identity.py` — listed identity vs inventory.
- `DAY 42/commissioning/supervised_brake.py` — HOLD-APPLY only; motion blocked.
- `DAY 42/commissioning/operating_modes.py` — available vs unsupported.
- `DAY 42/commissioning/traction_lock.py` — `commissioning_allows_traction()` is False.
- `DAY 42/commissioning/install_existing_hardware.py` — wraps the accepted
  installer, copies commissioning modules, writes `TRACTION.lock`, refuses
  traction enable.
- Candidate `hold_runner.py` refuses `--first-motion-traction` when
  `TRACTION.lock` is present. Default remains off.
- `DAY 42/test_existing_hardware_commissioning.py` — targeted commissioning
  tests only.

No change to accepted traction transport or first-motion Owner wiring
beyond the candidate lock check.

## Practical installation procedure

Offline only in this task. Do not run on the Pi here.

1. Work from this branch. Confirm `hold_runner.py` at the target is Stage B
   SHA256 `ed9f67fdf45eee4e725edb46e11e58296882c5ebd17d09bda91f221c65f19488`.
2. Stage into an offline directory:

   ```text
   python "DAY 42/commissioning/install_existing_hardware.py" install --target-root <offline-root> --hold-runner <offline-root>/hold_runner.py
   ```

3. Confirm `install-journal.json`: `live_install` false, `traction_flag`
   false, `traction_locked` true, `live_motion` `BLOCKED`. Confirm
   `TRACTION.lock` exists. Confirm payload includes
   `lua_known_identity.py`, `supervised_brake.py`, `operating_modes.py`,
   `traction_lock.py`.
4. Do not pass `--first-motion-traction` or `--enable-traction`. The
   installer returns 2 if those flags are present.

Later live window (not executed here), HOLD/DISARMED, STOP latched,
inhibit active, VESC C/D isolated, both brakes physically clamped, STOP in
reach, no ARM:

5. Repeat the Stage B SHA check on the live `hold_runner.py`.
6. Install the same way to the live root. Leave `--first-motion-traction`
   unset. Restart existing HOLD-only Owner.
7. Confirm HOLD/DISARMED, STOP, inhibit, milliduty 0, PWM 999/999,
   ExternalNav TX off, `TRACTION.lock` present.
8. Optional: MAVFTP known-three GET in a separate exclusive readback
   window. Record listed identity. Do not record inventory PASS.
9. Operator watches L/R APPLY. That supports HOLD-APPLY only.
10. Rollback if SHA, sole serial owner, HOLD protections, or the lock fail:

    ```text
    python "DAY 42/commissioning/install_existing_hardware.py" rollback --target-root <root> --hold-runner <root>/hold_runner.py
    ```

## GitHub

Branch: `feature/ugv-day42-existing-hardware-commissioning`

GitHub SHA: d9ecdb0456b975d772a889e5db8a6bff3c1a228b

## Remaining blockers

- Complete Lua executable inventory: UNPROVABLE without SD removal.
- Brake position: no L/R sensors; motion and RELEASE stay BLOCKED.
- Live install, ARM, movement, and `main` merge: not authorized here.

EXISTING HARDWARE COMMISSIONING PACKAGE: READY

LIVE MOTION: BLOCKED
