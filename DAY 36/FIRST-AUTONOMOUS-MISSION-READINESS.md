# DAY 36 — First autonomous mission readiness

**Date:** 2026-12-07  
**Route asked:** HOME (0,0) → (2,0) → HOME (0,0), forward then back, no body turn.  
**Base main:** `da29dd7d69333b7055c2aa26d1040a291973d80e`  
**LIVE MISSION:** **BLOCKED**  
**SOFTWARE MISSION READINESS:** **PARTIAL**

PARTIAL means the 1-D controller and a DEMO panel exist. It does not mean the rover can run the mission. `LinearSimulator` and `UGV_LINEAR_DEMO` are not production control.

## What is actually wired

| Component | Existing implementation | Production / DEMO | Integration | Missing for the first real run |
|---|---|---|---|---|
| HMI task pick and start | `linear.js` START/STOP/RESET talks only to `/api/command` of `LinearSimulator` | DEMO | Hook is `UGV_LINEAR_DEMO=1` in `deploy_snapshot_20261116` only. Live tablet `index.html` from the Pi baseline has no `linear-mission` | Production screen: fixed task HOME→2 m→HOME, ready, start, running, done, aborted, brakes, optical valid/stale/lost, STOP, faults. No numeric X/Y/YAW |
| HMI → Owner | DEMO POST stays inside the simulator process | DEMO | Owner has no mission endpoint | One Owner admission check before any start |
| Admission | `GatedLinearMotion` forces `duty=0` and `real_hardware=false` while STOP is latched, movement is blocked, TX is on, armed, RELEASE is active, or repair is unconfirmed | Prepared, not in Owner | Not called by the live Owner | Live locks must feed this gate. Passing the gate still must not move the rover until an admitted output exists |
| Absolute optical coordinates | Owner already publishes an optical pose. `along_track.along_of` is the existing metres-along-axis projection | Production pose, offline projection | Not passed into `LinearMotionController` | `PoseSample` from that pose. No new coordinate adapter |
| `LinearMotionController` | Waypoints, FORWARD/REVERSE from Δs without yaw flip, duty capped at ±2%, arrival when distance ≤ 0.05 m and speed ≤ 0.02 m/s, wait for stop before reversal, in-memory STOP latch | Controller logic; every command is marked simulation | Not in the Owner loop | Call `tick` from Owner. Do not add a second controller |
| Straight command | `MotionCommand.duty` in ±0.02 | DEMO number | Nothing sends it to Pixhawk or VESC. `real_hardware` is hard-coded false. `GatedLinearMotion` labels even an unlocked tick `SIM_ONLY` | One admitted ±2% body-axis output on the existing Owner command path. ExternalNav TX stays off |
| Pixhawk / actuators | HOLD, DISARMED, brake PWM 999/999, STOP latch, TX off | Production safety | No mission command | The output above |
| Target reached | `remaining ≤ 0.05` and `speed ≤ 0.02`, then index advances | DEMO, using the speed the caller supplies | Simulator invents speed from duty | Speed and position from the vehicle, not from the mock integrator |
| Full stop before reverse | If direction must change and speed > 0.02, duty stays 0 (`WAIT_STOP_BEFORE_REVERSAL`) | DEMO rule | Same speed source | Real stop, then existing brake APPLY, then the reverse leg |
| Reverse to HOME | Waypoints `[0, 2, 0]` in `linear_2m_route.prepare_home_2m`. Reverse is a negative duty, not a yaw change | Prepared offline | Not executed | Same output path, sign reversed, heading unchanged |
| Mission end | Phase `HOLDING`, duty 0, note `MISSION_COMPLETE` | DEMO | Does not command brake servos | Existing APPLY (999/999) and Owner STOP at completion |
| Brakes | Production APPLY command and the physical-acceptance card | Production brakes, separate from this mission | Mission code never calls them | APPLY at end, at direction change, and on every fault below |
| STOP | Simulator `stop` latches the controller until RESET. Owner STOP latch is a different flag and blocks movement | Both exist, not connected | Tablet STOP for this mission is absent on the live HMI | One STOP that latches Owner, applies both brakes, and refuses a new start without a new admission |

## Faults in the current controller

| Fault | In this code | Real mission |
|---|---|---|
| Optical pose missing or not finite | `POSE_STALE`, phase FAULT, duty 0. A later START is a new command; the tick does not resume by itself | Required, and must also APPLY brakes |
| Stale coordinates | Same `fresh=false` path | Required |
| Coordinate jump | Not checked | Missing. Must STOP and APPLY. No auto-resume |
| Pixhawk link loss | Not checked | Missing. Use the existing heartbeat-loss stop. No auto-resume |
| Pixhawk reboot | Not checked | Missing. Same stop. No auto-resume |
| Wi-Fi loss | Not checked. Brake-page session loss is not a mission stop | Missing. Loss of the tablet must STOP and APPLY |
| STOP | In-memory latch until RESET | Must drive the Owner STOP and both brakes |
| Target never reached | No timeout | Missing. STOP and APPLY |
| Stop not confirmed | Arrival trusts `pose.speed_m_s`. The simulator writes that speed itself | Missing. Do not start the return leg on a mock speed |

Accepted Stage B tests were not re-run.

## Minimum later implementation

Do not start it under this task.

1. **Production mission panel.** Missing: select the fixed 0→2→0 task, show ready / running / done / aborted, brakes, optical status without numbers, and STOP. Use the existing `linear.js` actions as the interaction model, on the live HMI, talking to Owner rather than `LinearSimulator`. Files: live `index.html`, its script, and the HMI route that today has no mission API. Needed so the operator can start and stop the one task.
2. **Owner runs the existing controller.** Missing: admission, then `LinearMotionController.tick`. Pose `s` comes from `DAY 34/prep/along_track.py` `along_of` on the optical pose Owner already has. Files: the Owner loop that will call `tick`, and `along_track.py` as the projection. No second controller and no new frame adapter. Needed so the route uses absolute optical metres.
3. **One ±2% output.** Missing: a send of `MotionCommand.duty` on the Owner path that already owns actuation. Files: that Owner output and its inhibit. ExternalNav TX stays off. Needed because a duty value in memory does not move the rover.
4. **Brakes on stop, reversal, faults, and completion.** Missing: call the existing APPLY path and set the Owner STOP latch. Files: Owner brake command already used for HOLD. The controller only zeros duty. Needed so a lost pose, lost link, Wi-Fi drop, missed target, or STOP cannot leave the rover rolling, and so motion cannot restart without a new admitted start.

## Not a permit

POWER1, hardware acceptance, Stage B live install, brake physical acceptance, and optical 2 m are still pending. This document does not clear them.
