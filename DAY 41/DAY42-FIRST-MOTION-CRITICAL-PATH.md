# DAY 42 — FIRST MOTION CRITICAL PATH

Goal: approach the first real controlled run. Do not start the day with a repeated large audit.

Mission, when later admitted:

`HOME → 2 m forward → full stop → HOME`

Rules that stay in force:

- Forward and reverse only.
- Duty limit ±0.02.
- Turns forbidden.
- Direction change only after a confirmed full stop.
- STOP is terminal.
- No automatic resume.

## Minimum path

1. **Startup after the actual new boot.** After power-on, take one short read-only state check. If boot ID, FC uptime, or profile changed, do not reuse DAY41 5MIN USB or 35MIN HOLD PASS. Run a new 5MIN USB window, then a new 35MIN HOLD window, only if the new boot requires them. Do not repeat those windows on an unchanged boot without a new technical reason.
2. **Lua inventory after equipment appears.** Card reader plus confirmed hardware write-block. Then the accepted SD procedure. Do not reopen MAVFTP completeness work.
3. **Physical brake acceptance.** Operator card, separate admission, physical L/R confirmation. PWM is not clamp proof.
4. **Remaining traction integration blockers.** Targeted independent acceptance of candidate `b01f16f7a75bbd23e43f7efee1465a471fa70ced` if still unpublished. Then admitted Owner `bind_serial_tick` attach. Mission Lua is not installed. HOLD Lua still APPLY-locks outside HOLD/DISARMED.
5. **Install accepted software only after separate admission.** WEB MANUAL, D6.13, and traction remain uninstalled. Stage B is already installed and is not reinstalled by default.
6. **Optical calibration at 2 m.** Separate admission. No traction during calibration.
7. **Prepare the first controlled run.** Only after the previous gates and a new motion admission.

## Do not create false blockers

Already accepted unchanged components stay accepted for their original scope:

- Stage B install and post-install acceptance.
- DAY41 5MIN USB and 35MIN HOLD retry, while boot `bb644826-93ac-4107-9403-bb0d58db7583` remains current.
- MAVFTP parser acceptance for received pages.
- SD inventory method acceptance.

## Real blockers that stay named

- SD inventory live run BLOCKED until reader and write-block exist.
- Live Lua hashes UNCONFIRMED.
- Physical brake acceptance NOT RUN.
- Traction independent acceptance NOT RUN.
- Traction software not installed.
- `BRAKE_POSITION_SENSOR_ABSENT`.
- Live motion BLOCKED.
