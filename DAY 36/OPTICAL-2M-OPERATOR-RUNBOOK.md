# DAY 36 — Optical 2 m operator runbook

**Status:** instruction only. Physical test **BLOCKED**.  
**Base main:** `da29dd7d69333b7055c2aa26d1040a291973d80e`  
**Startup check (not repeated):** PASS `6dd411dcd78992a6cef11d10a37d2889e64f43b0`  
**Accepted Stage B (do not install):** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`

This file does not start a recorder, a camera, a service, or motion.

## Recorder

DAY 35 stationary acceptance used `record_optical_standalone.py`.  
Private copy: `C:\Users\user\Documents\UGV-Day35-secure-20261204\optical-standalone\record_optical_standalone.py`  
Proven window in `optical-standalone/run/meta.json`: `--seconds 60 --hz 20`.

The script polls `http://127.0.0.1:8084/api/externalnav` and writes `rover_world_x`, `rover_world_y`, `rover_yaw` with the existing `aruco_active_marker_selector_v8` compose and `pose_transform_2d.camera_to_rover_pose`. It does not open the camera. It exits if `camera_thread_alive` is not true, if `tx_enabled` is not false, or if `sent` is not 0. It aborts if TX turns on during the window.

Do not use `probe_cam.py` or `manual_2m_record.py` for this run. Both take a camera client. Owner already holds the camera. `analyze_manual_2m.py` reads the validator CSV (`timestamp`, `frame_index`, `pose_source_marker`). It does not read this recorder's `pose.csv`. No new analyzer is added here.

## Exact command (do not run in this task)

On the Pi, with that existing file as the program, and `OUT` a directory that does not exist yet:

```bash
python3 record_optical_standalone.py --out "$OUT" --seconds 300 --hz 20
```

`--hz 20` is the DAY 35 rate. `--seconds 300` is only the timer: the script stops on the clock, not on `q`. The route is 4.0 m. At the card limit of 0.10 m/s the motion alone is 40 s, before dwell at nine marks, so the DAY 35 value `--seconds 60` does not cover 0 → 2 → 0. 300 s is the recording window, not an acceptance limit.

After an admitted run, copy `pose.csv`, `meta.json`, and `summary.json` to Windows and remove them from the Pi. This preparation does not copy the script to the Pi and does not create `OUT`.

## Operator steps

1. Do not start until the safety block below is confirmed by the operator. Until then the physical test stays blocked.
2. Mark the floor at 0, 0.5, 1.0, 1.5, and 2.0 m from the front datum along the corridor. No body turn on the way back.
3. Confirm the existing Owner stream: `camera_thread_alive=true`, `tx_enabled=false`, `sent=0`. Do not start a second camera.
4. Start the command above. Keep ExternalNav TX off.
5. At each mark, hold the platform and write the Pi wall time next to the mark. Order: HOME, 0.5, 1.0, 1.5, 2.0, 1.5, 1.0, 0.5, HOME.
6. Keep the heading of the outbound leg. Do not yaw the body 180°.
7. Let the timer finish. Do not ARM, RELEASE, or enable TX to end the record.
8. Compare `rover_world_x` / `rover_world_y` / `rover_yaw` at those times with the table. Do not open `confirmed_sections` from this file.

## Acceptance thresholds

From `DAY 34/prep/OPTICAL-2M-CARD.json` and `DAY 34/prep/vendor/manual-2m/ACCEPTANCE.md`:

| Check | Limit |
|---|---|
| Along-track error at each mark | ≤ 0.10 m |
| Cross-track error | ≤ 0.10 m |
| Yaw drift over the section | ≤ 5° |
| Gap between valid poses | ≤ 0.2 s |
| Same-frame marker-change jump | ≤ 0.10 m |
| Speed cap on the card | ≤ 0.10 m/s |
| Heading | outbound heading, no body reversal |

Frame: `HOME_FRONT_DATUM`, +X forward, +Y left. These limits describe the recording. They are not a pass of the physical run. `SECTION_CANDIDATE` is not produced, because that verdict belongs to `analyze_manual_2m.py` on a validator CSV.

Calculated route visibility (DAY 35, yaw 0°) is already PASS and is not repeated. It is not a recognition test.

## Control points

| # | Mark | Tape from front datum | Body |
|---|---|---|---|
| 1 | HOME | 0.0 m | outbound heading |
| 2 | 0.5 | 0.5 m | same heading |
| 3 | 1.0 | 1.0 m | same heading |
| 4 | 1.5 | 1.5 m | same heading |
| 5 | 2.0 | 2.0 m | same heading |
| 6 | 1.5 | 1.5 m | same heading, no turn |
| 7 | 1.0 | 1.0 m | same heading, no turn |
| 8 | 0.5 | 0.5 m | same heading, no turn |
| 9 | HOME | 0.0 m | same heading, no turn |

At each row the optical along-track value is the tape ± 0.10 m, cross-track is 0 ± 0.10 m, and yaw stays within 5° of the yaw recorded at row 1.

## Physical safety

Documented method (`DAY 34/prep/vendor/manual-2m/DYNAMIC-2M.md` and the 2 m card): VESC C/D unpowered, a helper with E-stop, brakes handled by a separate admitted procedure, then a slow roll. This optical recorder does not command brakes.

That method is **not confirmed** for this vehicle today.

Last startup record (not rechecked now): software state was DISARMED, brake PWM 999/999, STOP latched, `movement_allowed=false`, ExternalNav TX off. The operator did not confirm POWER1, physical traction isolation, physical APPLY of both brakes, or a fixed platform.

Missing before any movement:

- Operator confirmation that POWER1 is installed.
- Operator confirmation that traction is physically isolated.
- Operator confirmation that both brakes are physically APPLY while the platform is held.
- Operator confirmation that the platform is fixed until the move is admitted.
- A separate admission to release the brakes for a roll. This task forbids RELEASE and forbids bypassing the brake lock.
- Physical tape at the nine points, and a named person holding the platform.
- Corridor clearance. DAY 35 left clearance UNKNOWN.

Moving the platform against applied brakes is not the documented method. Releasing the brakes is not admitted. **Physical optical 2 m: BLOCKED. Status for the later test: PENDING.**

## Not done

No new code. Pi and Pixhawk unchanged. No DNS or Pi git checkout change. Camera and recorder not started. ArUco, EKF3, ExternalNav, Stage B, and HMI unchanged. No service restart. No ARM, RELEASE, or motion. ExternalNav TX left off.
