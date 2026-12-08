# DAY 36 — Stage D1/D2 velocity and stationary confirmation

**Branch:** `feature/ugv-day36-stage-d1-d2-velocity-stationary`  
**Base:** Stage C4 `d0f020643bd7f662013506a09f261460a200a3f5`  
**LIVE MISSION:** BLOCKED. Production velocity is UNCONFIRMED.

D1 reads the ATTITUDE object already stored by `PixhawkTelemetry.ingest` as `(monotonic reception time, message)`. It does not open serial and does not start a second reader. Body rates are `rollspeed`, `pitchspeed`, `yawspeed`, plus `time_boot_ms`, source identity, and the BootGuard session. The reception time is not treated as the flight-controller sample time. `alignment_error_s` stays empty, so a numeric twist is only an offline candidate.

`estimate_planar_twist` is called unchanged. The result is VALID or UNKNOWN with forward speed, lateral speed, optical time, and a reason. Missing or rejected data stays `None`, not zero. Duty and ESC RPM are not used. Reboot, reconnect, an unconfirmed marker handoff, a position jump, and localization loss drop the previous pair.

D2 is a separate window that starts after a stop request and uses new optical timestamps. The caller supplies the window bounds. DAY35 static noise (X RMS 1.5 mm, Y RMS 1.2 mm, yaw RMS 0.032°, X/Y peak-to-peak about 10 mm) is recorded as parked-platform noise, not as a production speed limit. The C2/C3 criterion 0.02 m/s is unchanged and is not a physical stop. CONFIRMED means the supplied optical window was quiet. `physical_stop` stays UNKNOWN. DISARMED is still required before MissionBackend accepts a speed.

Replay feeds the existing MissionBackend through mock sinks only. Reverse stays `REVERSE_BLOCKED_PENDING_ACCEPTANCE`. STOP, inhibit, fault, and the refusal to resume are unchanged. An ACK and a zero duty do not confirm brakes or a physical stop.

Tests: `python "DAY 36/stage-d1/test_velocity_stationary.py"` — 13 OK. MissionBackend and the Stage B package were not modified, so C1–C4 were not re-run.

Stage B zip was not modified and was not installed. POWER1 and hardware acceptance remain pending.
