# DAY 41 — COMPLETE TRACTION INTEGRATION

Offline only. No SSH, no Pi, no live installation, no ARM, no movement, no brake RELEASE, no real traction command on hardware, no safety bypass, no duty-limit increase, no main merge.

Baseline candidate: `f5d121c68c2d2165e08b7757b3ae36bfc3824e0d`.
Implementation: `7c791d5c2a30956444c79960e7342495b9243518`.
Branch: `feature/ugv-day41-real-traction-implementation`.

## Production Owner integration

`ProductionTractionLoop` / `attach_production_traction` bind to the Owner that already owns the Pixhawk descriptor and the 255/190 encoder. `bind_serial_tick(owner_tick, loop)` wraps the existing serial tick so `loop.tick(fd)` runs on the same `fd` after the Owner tick (after `brake.tick(fd)` in production). Integer fds use `os.write`, matching `BrakeLink`. Encoder `seq` is shared with brake `NAMED_VALUE_INT`. No second serial port is opened.

Lifecycle: attach once (second attach refused) → tick → 180 s mission timeout → `close()` publishes milliduty 0, latches STOP, detaches. A missing tick is covered by the existing 350 ms Lua lease.

Live install (not executed): after `brake.tick(fd)` set `reader.bench_tick = bind_serial_tick(owner_tick, attach_production_traction(...))`.

## ARM/DISARMED state integration

`ControlledMissionState` is the explicit mission phase machine. It never sends ARM, DISARM, or SET_MODE. Heartbeat `base_mode` bit 7 is observed only.

| Phase | Traction |
|---|---|
| `HOLD_DISARMED` | 0. WEB MANUAL / `hold_only` unchanged. |
| `DISARMED_GATE` | 0. DISARMED gate preserved even with admissions. |
| `ARMED_UNADMITTED` | 0. ARM is not permission. |
| `MISSION_READY` | 0. ARM plus independent admissions; waiting for explicit `start()`. |
| `TRACTION_ENABLED` | Planner duty, still capped at ±0.02. |
| `STOPPED` / `FAULT` | 0. No automatic resume. |

Independent admissions: `operator_admission`, `deployment_accepted`, `mission_admission`, `movement_permission`. All required. Loss of any while running latches STOP.

`GatedLinearMotion` is unchanged. HOLD-only still treats ARM as a block. `TRACTION_ENABLED` is a separate admitted state; DISARMED still zeros first.

## Brake/traction coordination

`BrakeTractionCoordinator` uses existing brake objects (`hold_only`, `traction_ready()`, `arbiter_state()`, `apply()`). WEB MANUAL traction remains 0. STOP/fault request APPLY only; this module does not RELEASE.

PWM, ACK, and mock feedback are rejected as physical proof. GPIO17 is the front STOP bumper, not a brake-position sensor.

**Hardware blocker (not bypassed):** `BRAKE_POSITION_SENSOR_ABSENT`. The repository has no independent left/right brake position switch or encoder. Physical RELEASE is only an operator-physical observation on the Owner snapshot, never derived from servo PWM.

## Safety gates preserved

STOP absolute priority, no auto-resume, duty ±0.02, forward/back only, reverse after confirmed stop, telemetry/pose/permission loss zeros traction, unconfirmed brakes zero traction, HOLD-only and WEB MANUAL protections remain, `GatedLinearMotion` not weakened.

## Targeted tests

`python -m unittest "DAY 41.test_real_traction_transport" "DAY 41.test_real_traction_integration" -v`

43/43 PASS (prior 21 transport + 22 integration). Stage B, MAVFTP, SD inventory, and WEB MANUAL audits were not repeated.

## Remaining software blockers

None for this integration package. Wiring `bind_serial_tick` into the live `hold_runner` is a live installation step, not a missing module.

## Remaining physical blockers

1. `BRAKE_POSITION_SENSOR_ABSENT` — no L/R position feedback; PWM/ACK cannot replace it.
2. Operator-physical brake observation is still required on the live Owner snapshot.
3. Brake RELEASE remains a separately admitted procedure; this code does not perform it.
4. VESC C/D isolation, mechanical restraint, independent STOP in reach.
5. WEB MANUAL HOLD Lua still forces APPLY outside HOLD/DISARMED; mission Lua install is a later admission.
6. Live ARM, MANUAL, and Owner fd attach are later operator admissions. This software does not ARM.
7. SD inventory remains BLOCKED and is not required here.

## GitHub candidate SHA

Integration: `82ba276b0db9ce588d8c178cd00aa55f27e9d95b` on `feature/ugv-day41-real-traction-implementation`.

TRACTION INTEGRATION COMPLETE: YES.

READY FOR TARGETED INDEPENDENT ACCEPTANCE: YES.

LIVE MOTION: BLOCKED.
