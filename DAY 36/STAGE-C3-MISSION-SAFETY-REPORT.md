# DAY 36 — Stage C3 mission safety

**Branch:** `feature/ugv-day36-stage-c3-mission-safety`  
**Base:** Stage C2 `d09eb112708e4424229f72160c320ab2f310031d`  
**LIVE MISSION:** BLOCKED. Duty stays in `MockMotionSink`. Brake requests stay in `MockBrakeSink`.

`MissionBackend` now applies the accepted safety contracts without a second Owner or a second motion controller.

- STOP uses the existing Owner `stop_latch`. Inhibit uses `inhibit_blocked` or an explicit inhibit fact. Bumper contact `PRESSED` is the `FRONT_PRESSED` event from `OwnerProductionStop`.
- FC reboot uses `BootGuard.observe`. A reboot aborts, drops the admission, and does not resume. Heartbeat age above 1.5 s, or `heartbeat_fresh` false, faults and marks delivery UNKNOWN.
- Wi-Fi loss uses `source_loss_effect('AUTO')` → `SAFE_STOP`. Owner loss uses `auto_failsafe_causes()`. IPC error faults the same way.
- `movement_allowed` false is still the normal Owner value and does not abort. A granted permission that becomes false, or an explicit revoke, aborts. Restoring it does not resume.
- An IPC ACK older than the 0.35 s `ControlSession` lease is ignored. No ACK sets `movement_allowed`.
- APPLY is a separate mock request from ZERO. `REQUESTED`, ACK, PWM, and dispatch are not physical APPLY. Physical state stays UNKNOWN until `brake_physical` is `APPLIED`. If the Owner or FC channel is down, delivery and physical state are UNKNOWN.
- Reverse stays blocked. The accepted brake contract needs STOP RESET and RELEASE before traction, and C2 still requires DISARMED for stop confirmation. This stage does not ARM, RELEASE, or RESET.
- HOME completes only after ZERO, a later APPLY, a new stillness confirmation, and independent brake confirmation. Software zero is not a physical stop.

`estimate_planar_twist` still needs a gyro sample. `optical_measurement` has none. The tree's `PixhawkTelemetry.snapshot` publishes ATTITUDE yaw, not body rates, and that class opens a serial port, so it is not connected. Missing gyro remains UNKNOWN. That is the production speed blocker.

Tests: `python "DAY 36/stage-c3/test_mission_safety.py"` — 13 OK. C1 regression 9 OK. C2 regression 11 OK. The two route tests now expect blocked reverse and the home brake gate.

Stage B package was not modified and was not installed. POWER1 and hardware acceptance stay pending.
