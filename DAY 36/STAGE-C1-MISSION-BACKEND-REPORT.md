# DAY 36 — Stage C1 mission backend

**Branch:** `feature/ugv-day36-stage-c1-mission-backend`  
**LIVE MISSION:** BLOCKED. Backend is inactive until `activate_isolated_test()`. Output is `MockMotionSink` only.

`MissionBackend` wraps the existing `LinearMotionController` and `along_of`. One Owner slot. No second controller. Route accepted only as HOME (0,0) → (2,0) → HOME (0,0) in `HOME_FRONT_DATUM`. States: prepared, admitted, running, completed, aborted, fault. Complete only after reached `[0, 2, 0]`. STOP, Owner `stop_latch`, or an invalid pose ends the mission, zeroes the sink, and does not resume. `movement_allowed` stays false. Duty stays within ±2% and is not a speed. Zero sink duty is not a physical stop and not brake APPLY.

Tests: `python "DAY 36/stage-c1/test_mission_backend.py"` — 9 OK.

Stage C2 still missing: live optical pose, production HMI, a real ±2% Owner output, brake APPLY on stop and completion. Not started.
