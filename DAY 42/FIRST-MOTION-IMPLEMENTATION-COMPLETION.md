# DAY 42 — FIRST MOTION IMPLEMENTATION COMPLETION

Offline only. No SSH, no Pi install, no ARM, no movement, no RELEASE, no safety bypass, no main merge.

Baseline DAY41 backup: `46b398ce58e84b7849f9e2c7094f912755018603`.
Traction candidate preserved: `b01f16f7a75bbd23e43f7efee1465a471fa70ced`.
D6.13 candidate unchanged: `4adff5ee5730c003fe5684342976be0fb820caa0`.
Branch: `feature/ugv-day42-first-motion-completion`.

DAY42 live facts used as context only, not re-audited: Stage B ACCEPTED, HOLD/DISARMED, FC readback 1/0 PASS, 5MIN USB 206/206 PASS, Owner PID 20185.

## Targeted acceptance of the traction candidate

`python -m unittest "DAY 41.test_real_traction_transport" "DAY 41.test_real_traction_integration"`

43/43 PASS. The original DAY41 files were not rewritten.

Concrete software defects found in that candidate:

1. Missing telemetry freshness defaulted to True.
2. Missing inhibit proof defaulted to unblocked.
3. Production `hold_runner.py` had no Owner hook after `brake.tick(fd)`.
4. Mission Lua could apply throttle while DISARMED, while WEB MANUAL/HOLD-only was active, or while brake PWM was APPLY.
5. WEB MANUAL and mission profiles had no explicit mutual exclusion.
6. No standard installer/rollback existed.

## Completed implementation

DAY42 copies live in `DAY 42/first-motion/`. The DAY41 candidate remains the preserved baseline.

- Fail-closed telemetry and inhibit in `owner_loop.py`.
- Mission Lua zeros throttle unless MANUAL, armed, not WEB MANUAL, not APPLY-only, and brake command is not APPLY. PWM remains a command interlock, not physical proof.
- `profile_alignment.py` keeps WEB MANUAL traction at 0 and refuses automatic profile change.
- Duty limit stays ±0.02. Forward/back only. Reverse only after confirmed stop. STOP terminal. No automatic resume.

## Production Owner integration

`owner_wiring.py` wraps the existing Owner tick after `brake.tick(fd)`. Same fd, same 255/190 encoder, no second serial port.

Candidate `hold_runner.py` attaches that loop only when `--first-motion-traction` is set. Default HOLD-only keeps milliduty 0. Unadmitted attach leaves the original tick unchanged. The live HOLD-only launcher is unchanged.

## Mission profile integration

WEB MANUAL remains HOLD mode 4, DISARMED, SERVICE 3, APPLY-only 0, traction 0. Mission profile requires MANUAL, armed after admissions, APPLY-only 0, and no WEB MANUAL. HOLD-only still blocks mission traction. `ugv_brake.lua` protections were not weakened.

## Installer and rollback

`DAY 42/install_first_motion.py` installs only against the Stage B SHA, writes a backup, and rolls back to that SHA. Offline tests used a temporary directory. Live install was not executed. Traction flag stays off.

## Targeted tests

- Candidate 43/43 PASS.
- DAY42 `python -m unittest "DAY 42.test_first_motion_completion" -v`: 13/13 PASS.
- Admitted DAY42 loop still writes milliduty 200 after explicit start.
- Stage B, MAVFTP, SD inventory, WEB MANUAL, USB, and HOLD audits were not repeated.

## Remaining software blockers

- Live install not admitted and not executed.
- `--first-motion-traction` not enabled.
- Mission Lua not deployed.
- SD inventory live run still BLOCKED without reader and write-block.
- D6.13 and WEB MANUAL remain uninstalled.
- Optical 2 m calibration not done.
- Live motion admission not given.

## Required physical components

See `DAY 42/HARDWARE-BRAKE-POSITION.md`.

- Left brake position sensor, independent of SERVO5 PWM.
- Right brake position sensor, independent of SERVO6 PWM.
- Card reader and confirmed hardware SD write protection.
- No sensor model or wiring scheme is specified.

## Next practical installation steps

See `DAY 42/INSTALL-ROLLBACK.md`. After a separate admission: verify Stage B SHA, backup, install modules and candidate Owner, keep the traction flag off, restart HOLD-only, confirm protections, then later admit SD inventory, physical brakes, Lua, traction flag, optical 2 m, and first motion.

## GitHub SHA

Published implementation SHA: `24dec3e4d1a882e28f4fab683b83f754c1e9b28f`.

INTEGRATED PACKAGE READY: YES.

LIVE MOTION: BLOCKED.
