# DAY 39 — First linear motion implementation

Offline candidate for a first controlled straight run of 2.0 m. Physical motion is not enabled.

## Baseline

- Branch base: `21e273120d89585a742c094e0e1cf136b79a21f6` (DAY 38 checkpoint).
- Motion plan: `d7e74565cebfe1eb8672ceb7e5cbaba8fcf58781`. The plan was not edited.
- D6.12 functional candidate `a18bb6037dfaa5da47cf3d584898c4f507de5b70`: targeted startup checks passed earlier. Independent acceptance is still pending. This work does not accept D6.12.
- D6.11 independent result remains FAIL `3bcf87dfc9eb06ecec4284e01a0e6cbc97dd3bbc`.

## What was added

`ProductionMotionAdapter` in `DAY 39/first-linear/production_motion.py` attaches to one existing Owner. It uses that Owner's `MissionBackend` when one is already attached, and otherwise creates one backend and attaches it. The duty command comes from that backend's `LinearMotionController`. A second adapter on the same Owner raises. The adapter opens no port and creates no second serial owner.

`publish(fd, duty)` does not call `fd.write`. There is still no production message that carries traction duty on the Owner link, so the method returns `NO_PRODUCTION_TRACTION_TRANSPORT` and zero bytes. `real_output_enabled` stays false. `enable_real_output()` raises and does not flip the flag.

The first profile, used only when that controller has no waypoints yet, is a single forward target at 2.0 m. An existing waypoint list is not rewritten. Reverse direction and a negative duty request zero the mock sink and do not move. Duty is not treated as speed. The ±0.02 limit is unchanged. Timeout is a 180 s wall clock, not a velocity.

A missing required gate fail-closes. STOP, inhibit, an invalid brake state, a stale HEARTBEAT, a stale optical pose, unverified alignment, a fault, target arrival, and timeout latch a terminal stop. A later fresh sample does not resume. Inhibit is not cleared. PWM and ACK are not accepted as physical brake proof. Completion without a separate operator physical observation stays `UNKNOWN`.

The current mission panel shows readiness, block reasons, target distance, traveled distance, motion state, brake state, STOP, and the completion result. X, Y, and yaw are not added.

## Tests

`DAY 39/first-linear/test_first_linear.py`, 14 tests, no hardware: PASS.

Covered: real output disabled by default; missing admission; STOP; inhibit; invalid brake; stale HEARTBEAT; stale optical pose; unverified alignment; forward-only mock duty within ±0.02 with zero published bytes; reverse rejected; completion at 2.0 m; timeout; no automatic resume; one adapter per Owner; panel text has no yaw.

Two existing HMI checks that read the changed mission panel also passed: `test_index_keeps_brakes_stop_and_hides_mission_pose` and `test_prepare_stop_and_no_resume_after_reconnect`.

## Package

`DAY 39/first-linear/ugv-first-linear-motion.zip`

- size 17889
- SHA256 `290d8cac7c094dabb55cc29e5f6be77a140149c6e7d615cfe3ca8929648b5bfa`

Per-file hashes are in `DAY 39/first-linear/PACKAGE-SHA256.txt`. Install, rollback, and the acceptance order are beside the zip. Do not install this on the rover.

## Blockers

Software: no authoritative production traction transport. Live deployment and live motion stay blocked. Stage C/D independent acceptance, including D6.12, is not finished.

Hardware, as stated for this day and still pending: HOLD acceptance, physical brake acceptance, optical alignment verification, Stage B live installation. USB stability 35 min, a stable HEARTBEAT, and zero FC reboots do not authorize traction. ExternalNav TX stays off.

## Status

- OFFLINE IMPLEMENTATION: PARTIAL
- LIVE DEPLOYMENT: BLOCKED
- LIVE MOTION: BLOCKED
- Raspberry Pi modified: NO
- Pixhawk modified: NO
