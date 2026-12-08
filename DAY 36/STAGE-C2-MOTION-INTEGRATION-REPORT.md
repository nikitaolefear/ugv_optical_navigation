# DAY 36 — Stage C2 optical motion integration

**Branch:** `feature/ugv-day36-stage-c2-motion-integration`  
**Base:** Stage C1 `3096d1d7283702b87f324b41a49562bd2981aeff`  
**LIVE MISSION:** BLOCKED. Output remains `MockMotionSink`. ExternalNav TX stays off.

`MissionBackend` now accepts an Owner-shaped optical sample: `optical_measurement.acquired_at`, `age_s`, `fresh`, `source_marker`, `pose_fresh`, `reason`, and absolute rover X/Y/yaw. Camera X/Y/yaw goes through the existing `camera_to_rover_pose`. Track position is the existing `along_of` in `HOME_FRONT_DATUM`. The optical pipeline, marker map, and `pose_transform_2d` are unchanged.

Freshness uses the measurement clock. `now - acquired_at` and `age_s` must both be ≤ 0.2 s (`OPTICAL-2M-CARD` `max_gap_s`). A fresh poll time does not refresh an old `acquired_at`. The same `acquired_at` is `DUPLICATE_POSE` and is not a new measurement.

`estimate_planar_twist` is the unchanged function from `0783e1f:navigation/odometry_twist.py`. It returns a speed only for two poses of the same marker in {23, 24, 25} plus a time-aligned gyro. The live Owner optical sample has no gyro. Missing gyro, a marker change, or a failed twist is `UNKNOWN`, not 0. Duty is not a speed. A flat pose with no `speed_m_s` is also `UNKNOWN`.

`check_stopped` was not applied. It only checks pre-filled `hold_at` and `stationary_at`. It does not measure displacement, and the Owner optical sample does not carry those stamps. The 0.025 m / 0.6 s figures are not in that function or in the current tree, so they were not introduced. Stop confirmation requires a twist whose planar speed is ≤ the controller's existing 0.02 m/s, pose age ≤ 0.2 s, and FC `disarmed` with heartbeat age ≤ 1.5 s (`check_hold_only`). Otherwise the controller is not given a stopped speed, so it cannot reverse or complete. A position jump above 0.10 m faults. A marker change resets the twist pair. Localization loss faults, clears the pair, and does not resume.

Isolated route HOME → (2,0) → HOME: forward duty only after a confirmed stop at HOME, zero mock duty while still moving at TARGET, reverse only after a confirmed stop, complete only after a confirmed stop at HOME. Invalid or stale input faults and zeros the sink. STOP and the Owner stop latch abort. Duty stays within ±2%. Zero mock duty is not a physical stop and not brake APPLY.

Tests: `python "DAY 36/stage-c2/test_optical_motion.py"` — 11 OK. Stage C1 regression: `python "DAY 36/stage-c1/test_mission_backend.py"` — 9 OK.

Stage C3 is still open: live optical feed, a real gyro on the Owner sample, production HMI, a real ±2% Owner output, and brake APPLY. POWER1 and hardware acceptance stay pending. Stage B package was not modified and was not installed.
