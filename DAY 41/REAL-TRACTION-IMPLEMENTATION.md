# DAY 41 — REAL TRACTION IMPLEMENTATION

Offline only. No SSH, no Pi, no live installation, no real traction command on hardware, no ARM, no movement, no RELEASE, no safety bypass, no duty-limit increase, no main merge.

Baseline D6.13 candidate: `4adff5ee5730c003fe5684342976be0fb820caa0`.
Branch: `feature/ugv-day41-real-traction-implementation`.

SD inventory remains BLOCKED for lack of equipment. That blocker did not stop this traction transport.

## Actual hardware interface

Rover 4.7.2 MANUAL drives traction with `g2.motors.set_throttle()` from RCMAP_THROTTLE=3 into VESC C/D. Lua brakes own SERVO5/6 functions 94/95 only and do not intercept that motor path. `RC_OPTIONS` bit 1 blocks MAVLink `RC_CHANNELS_OVERRIDE`. Physical CAN is documented disconnected and is not used.

Owner already commands the FC on serial as MAVLink2 `NAMED_VALUE_INT` msgid 252, sys 255, comp 190 (same encoder as `UGVBRAKE03` / `UGVWEBMAN1`). Channel index is existing `UGVB_LINK`. The Codex arbiter already accepts AUTO `remote.traction` in [-1, 1]; WEB traction stays 0.

The Rover scripting API on that same throttle path is `vehicle:set_steering_and_throttle(steering, throttle)`. Steering is held at 0.

## Missing component

D6.13 `ProductionMotionAdapter.publish()` returned `NO_PRODUCTION_TRACTION_TRANSPORT`, `published_bytes=0`, `real_output_enabled=False`, and never called `fd.write`. `LinearMotionController` already planned ±0.02 duty for `[0, 2, 0]`. Nothing serialized that duty onto the Owner link. Mock duty logs are not that transport.

## Implemented functionality

`DAY 41/real-traction/owner_traction_transport.py` packs milliduty = duty × 10000 into `NAMED_VALUE_INT` name `UGVTRACTN1` on the existing Owner encoder. ±0.02 → ±200. Over-limit duty is refused, not raised. A caller-supplied Owner `fd` receives the 30-byte MAVLink2 frame. Packets match pymavlink `MAVLink_named_value_int_message` byte-for-byte. Missing `fd` is not a write.

`ugv_auto_traction.lua` consumes that name on `UGVB_LINK`, rejects milliduty outside ±200, and applies `vehicle:set_steering_and_throttle(0, duty)` with |duty| ≤ 0.02. Lease 350 ms. MANUAL required. `RC_OPTIONS` bit 1 required. Off-trim CH3 holds throttle at 0. The script does not own 94/95, does not ARM, and does not RELEASE.

`auto_traction_command.lua` builds the existing AUTO `remote={fresh, brake, traction, reset}` table with traction capped at ±0.02.

Mission package `HOME → 2 m → full stop → HOME`: waypoints `[0.0, 2.0, 0.0]`, steering 0, no turns.

## Integration with linear controller

`LinearTractionMission` calls existing `LinearMotionController` and `GatedLinearMotion`. It does not add a second planner. Reverse uses negative body-axis duty after a confirmed stop (`speed ≤ 0.02 m/s`). The D6.13 `REVERSE_BLOCKED_PENDING_ACCEPTANCE` mock-backend rule is not used here; reverse is gated by stop confirmation only. Completion publishes milliduty 0. Mock sinks are not the output path.

## Safety gates

Not bypassed:

- `GatedLinearMotion` still zeros duty on STOP latch, missing movement permission, ExternalNav TX, ARMED, active WEB RELEASE permit, or unconfirmed repair.
- Transport STOP latches; a later admitted tick cannot resume without explicit `reset()`.
- Loss of heartbeat, pose, telemetry, movement permission, inhibit, fault, or brake confirmation (UNKNOWN / PWM / ACK are not proof) zeros milliduty and terminates. No automatic resume.
- Steering ≠ 0 is rejected.
- Duty cap remains 0.02.

## Targeted tests

`python -m unittest "DAY 41.test_real_traction_transport" -v` → 21/21.

Covered: milliduty ±200, over-limit refuse, Owner 255/190 msgid 252 write, pymavlink round-trip, STOP latch, telemetry/permission/brake loss, reverse only after stop, HOME→2 m→HOME forward then reverse then zero, existing motion-gate STOP, Lua wire/throttle contract. Stage B, WEB MANUAL, MAVFTP, and SD inventory were not re-run.

## Remaining implementation blockers

- This session did not install Lua, open Owner serial, ARM, RELEASE, or reconnect VESC.
- Installed WEB MANUAL `ugv_brake.lua` requires HOLD and DISARMED; leaving HOLD or ARMING forces brake APPLY. First live motion needs a separately admitted brake profile that can sit in MANUAL without fighting this script.
- `GatedLinearMotion` zeros duty when `armed=True`; Rover motors require ARM. Live motion needs a separately admitted gate update. This code does not ARM and does not bypass the gate.
- VESC C/D isolation, physical brake RELEASE admission, and optical pose on the live Owner loop are still live prerequisites.
- SD inventory remains BLOCKED and is not required for this software.

## Required live installation steps

Not executed here.

1. Keep VESC ±2% unchanged. Confirm mechanical restraint and independent STOP.
2. Copy `ugv_auto_traction.lua` to `/APM/scripts` and `auto_traction_command.lua` to `/APM/scripts/modules` only under a new admission. Do not load `tank_mixer_from_pixhawk.lua`.
3. Keep `UGVB_LINK`, `RC_OPTIONS` bit 1, `RCMAP_THROTTLE=3`. Do not enable RC override. Do not use CAN.
4. Owner must pass its existing serial `fd` into `OwnerTractionTransport.publish` from the live pose loop. This package does not open a port.
5. Brake RELEASE remains a separate admitted procedure. Traction stays zero without operator-physical brake confirmation.
6. ARM, MANUAL, and VESC reconnect are later operator admissions. This software does not perform them.

## GitHub candidate SHA

Implementation: `7c791d5c2a30956444c79960e7342495b9243518` on `feature/ugv-day41-real-traction-implementation`.

REAL TRACTION SOFTWARE IMPLEMENTED: YES.

READY FOR TARGETED INDEPENDENT ACCEPTANCE: YES.

LIVE MOTION: BLOCKED.
