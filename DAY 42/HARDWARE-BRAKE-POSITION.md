# DAY 42 — brake position hardware

Factual needs only. No sensor model, GPIO map, or wiring scheme is agreed in this repository.

## Existing brake command path

- Left brake: SERVO5, function 94, APPLY 999, RELEASE 2000.
- Right brake: SERVO6, function 95, APPLY 999, RELEASE 2000.
- GPIO17 is the front STOP bumper. It is not a brake-position sensor.
- PWM, ACK, and mock feedback are not physical proof.

## Required physical components

1. One independent left-brake position sensor on the left mechanism.
2. One independent right-brake position sensor on the right mechanism.
3. Each sensor must report two stable states: clamped and released.
4. Each sensor must be readable independently of SERVO5/SERVO6 PWM.
5. Until those two sensors exist and are admitted, `BRAKE_POSITION_SENSOR_ABSENT` stays. Operator-physical L/R observation remains required.

## Still required, separate from the sensors

- Card reader for the Pixhawk SD card.
- Confirmed hardware write protection for that card.
- VESC C/D physically isolated until a separate traction admission.
- Rover mechanically restrained.
- Independent STOP in reach.
- Both brakes physically clamped until a separate RELEASE admission.

## Not specified

- No agreed sensor brand or model.
- No agreed pinout.
- No agreed mounting drawing.
