# DAY 36 — First autonomous mission runbook

**Route:** HOME (0,0) → (2,0) → HOME (0,0). Forward, then back. No body turn.  
**LIVE MISSION:** **BLOCKED.** Do not start it from the tablet.

The production HMI on the Pi has no mission control. `LinearSimulator` and the DEMO panel are a mock plant. They do not command Pixhawk, VESC, or the brakes.

## What the operator can do now

1. Leave POWER1, traction isolation, both brakes, and platform fixation as a separate physical confirmation. This runbook does not collect them.
2. Use the existing brake screen only to see the brake command. PWM is not proof the mechanisms are clamped.
3. Do not look for a task named HOME → 2 m → HOME. It is not on the live tablet page.
4. Do not set `UGV_LINEAR_DEMO=1`. That flag starts a simulator, not the rover.
5. Leave ExternalNav TX off. Do not ARM, RELEASE, or SET_MODE for this mission.

## Intended order once a later task has built the four missing links

Each live step still needs its own admission. Hardware gates stay in front of this list.

1. Operator selects the single task HOME → 2 m → HOME. The screen does not show X/Y/YAW.
2. Owner reports ready only if STOP is latched, movement is not allowed until start, the rover is DISARMED, TX is off, both brakes are commanded APPLY, and the optical pose is fresh. Otherwise the start control stays off and the fault line says why.
3. Operator confirms start. One confirmation, one start. A repeated tap must not open a second move.
4. Rover drives forward along the optical axis to 2 m. Duty stays within ±2%. Heading does not turn around.
5. Owner reports the point reached only after position and a real stop. It applies both brakes and holds.
6. After that stop is confirmed, Owner drives back to HOME in reverse, same heading.
7. At HOME it stops, applies both brakes, and marks the task complete. A new move needs a new confirmation.

STOP at any time applies both brakes and latches the task aborted. Wi-Fi loss, optical loss, a stale pose, a coordinate jump, Pixhawk link loss, a Pixhawk reboot, a missed target, or a stop that cannot be confirmed do the same. Nothing starts again by itself.

## Abort now

If a screen offers a real move, or a duty other than zero, or ExternalNav TX on: do not confirm. Press the existing STOP if the vehicle is in a service window, keep the platform fixed, and stop the session.
