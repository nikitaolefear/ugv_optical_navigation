# DAY 42 — HARDWARE REQUIREMENTS

Factual needs only. No sensor model and no wiring scheme is invented here.

## Required before SD Lua inventory

1. Card reader for the Pixhawk SD card.
2. Confirmed hardware write protection for that card: a USB write-blocker, or a reader whose write-protect Windows reports as `IsReadOnly = True`.

On 12.12.2026 this Windows PC had neither a card reader nor a write-blocker. SD inventory execution stayed BLOCKED. Pixhawk was not powered down.

Ordinary Windows attach, the SD LOCK switch alone, and a software read-only flag are not accepted protection.

## Required before physical brake acceptance and first motion

1. Operator-physical confirmation of left and right brake position. PWM 999/999 is a command, not mechanical proof. Live diagnostics on 12.12.2026 reported `mechanical_brake_state=UNCONFIRMED`.
2. Independent left/right brake position feedback is absent in the repository: `BRAKE_POSITION_SENSOR_ABSENT`. PWM, ACK, and mock feedback do not replace it.
3. VESC C/D physically isolated until a separate traction admission.
4. Rover mechanically restrained.
5. Independent STOP in reach.
6. Both brakes physically clamped until a separate RELEASE admission.

Traction independent acceptance was not published. The hardware items above are those already recorded by the traction integration report and the live brake diagnostics. No additional sensor type is specified.

## Not required to invent

- No agreed brake-position sensor model.
- No agreed wiring diagram.
- No GPIO mapping beyond the already documented GPIO17 front STOP bumper, which is not a brake-position sensor.
