# DAY 42 HANDOVER — CURSOR №2 — 12.12.2026

Do not repeat Stage B, WEB MANUAL, MAVFTP, or SD inventory general audits.

Offline traction software is saved. It is not a permit to move the rover.

## Saved tip

- Traction candidate: `b01f16f7a75bbd23e43f7efee1465a471fa70ced`
- Branch: `feature/ugv-day41-real-traction-implementation`
- Closeout: `c08add255f54ec3053084e223f0bc7cba9486861`
- Backup: `backup/ugv-day41-20261212-cursor2`
- Reports: `REAL-TRACTION-IMPLEMENTATION.md`, `REAL-TRACTION-INTEGRATION.md`, `CURSOR2-FINAL-REPORT.md`

Keep trusted inhibit, HOLD/DISARMED, VESC isolation, and mechanical restraint until a new admission says otherwise.

## DAY42 practical list

1. **Targeted independent acceptance of the traction integration candidate** (`b01f16f7…` / backup tip). Do not reopen Stage B or WEB MANUAL package audits.

2. **Admitted live attach only:** one `bind_serial_tick` on the existing Owner fd after `brake.tick(fd)`. Do not open a second serial port. Do not ARM in that step.

3. **Brake physical proof.** Do not treat PWM, ACK, or mock as RELEASE. Hardware blocker `BRAKE_POSITION_SENSOR_ABSENT` stays until a real L/R position source or a signed operator-physical observation exists. RELEASE remains a separate admission.

4. **Mission Lua vs WEB MANUAL HOLD.** `ugv_auto_traction.lua` cannot run under the installed HOLD-only profile that APPLY-locks outside mode 4. Any profile change is a new admission. Do not load `tank_mixer_from_pixhawk.lua`.

5. **SD inventory** stays BLOCKED without equipment. Do not stop traction software work on that account. Do not claim executable Lua inventory from MAVFTP listing.

6. **First linear mission live path** (HOME → 2 m → stop → HOME) only after: independent traction acceptance, Owner hook installed, operator-physical brakes, VESC reconnect admission, MANUAL/ARM admissions, duty still ±0.02, STOP in reach, no auto-resume. None of those are implied by this handover.

## Do not

- Merge main.
- Raise duty above ±0.02.
- Bypass STOP, DISARMED, HOLD-only, or brake-unconfirmed gates.
- Re-run 5MIN USB, 35MIN HOLD, or full WEB MANUAL as a default.
- Treat Cursor №2 offline work as live motion PASS.

[Final report](CURSOR2-FINAL-REPORT.md).
