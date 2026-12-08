# DAY 36 — Stage D3 Owner integration

**Branch:** `feature/ugv-day36-stage-d3-owner-integration`  
**Base:** Stage D1/D2 `258be2918fe91568b4922bbd50d70b012bfb23e2`  
**LIVE MISSION:** BLOCKED. The cycle has no physical output.

`OwnerMission` is one lifecycle on the Owner the caller already has. It attaches the existing `MissionBackend` to that Owner and reads the Owner's optical snapshot, `route_pose`, and the same telemetry `messages` cache. It does not construct a second Owner, a reader, or a MAVLink parser, and it does not call `PixhawkTelemetry.start` or `ExternalNav.tick`.

The optical worker's FRD `x/y/q` is converted back to `HOME_FRONT_DATUM` by the inverse of `flu_to_local_frd`. Camera `x/y/yaw` still goes through `camera_to_rover_pose`. `estimate_planar_twist` and `velocity_stationary.py` are unchanged. Production velocity stays `UNCONFIRMED`. A missing or stale sample stays `UNKNOWN`, not zero.

STOP uses the Owner latch and `MissionBackend.stop()`. Inhibit, reboot, and a lost Owner link abort. Restoring the link does not resume. Reverse stays `REVERSE_BLOCKED_PENDING_ACCEPTANCE`. Reaching TARGET does not complete the mission. The separate future check HOME → TARGET 2 м does not replace HOME → TARGET → HOME and does not return by itself.

Brake command, dispatch, SERVO5/SERVO6 PWM, optical stationary evidence, and an operator note are separate fields. The physical brake state stays `UNKNOWN`. No new sensors are required. `configure(real_output=True)` and the other hardware flags do not admit, arm, release, reset, change mode, or enable TX. The only outputs remain `MockMotionSink` and `MockBrakeSink`. VESC ±2% is unchanged.

Tests: `python "DAY 36/stage-d3/test_owner_mission.py"` — 9 OK. MissionBackend, D1/D2, and the Stage B package were not modified, so those suites were not re-run.

Stage B zip was not modified and was not installed. POWER1 and hardware acceptance remain pending.
