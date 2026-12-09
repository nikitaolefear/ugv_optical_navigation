# Production motion integration plan

Date: 09.12.2026.

Base: `579595160013dd949bf25b52571f5873ee9bacd6`. This document does not change that candidate. Physical outputs stay off.

The first future route is HOME → TARGET, 2 m forward, no turn, no return. Reverse stays blocked until its own acceptance. VESC duty stays ±2%.

## Existing traction interface

There is no production writer that sends traction duty to Pixhawk.

`LinearMotionController.tick` in `DAY 34/patches/linear-motion/linear_controller.py` returns a `MotionCommand` whose `duty` is clamped to `VESC_DUTY_LIMIT` (`0.02`). `MissionBackend.tick` in `DAY 36/stage-c1/mission_backend.py` passes a non-negative duty to `MockMotionSink.write` and calls `sink.zero()` for STOP, inhibit, reverse, and completion. `MockMotionSink` stores the number. It opens nothing.

The one Owner loop is `owner_tick(fd)` in `DAY 37/stage-d63/candidate/owner/stop_latch_test/hold_runner.py`. It already calls `mission_runtime.cycle(reader.clock())` after `brake.tick(fd)`. That cycle does not write `fd`. `BrakeLink.traction_ready` returns `False`.

Pixhawk MANUAL and the existing servo path to the VESC remain the vehicle traction path. A future duty command has to be published on this same `fd`, from this same process. No second MAVLink connection and no second Owner.

## Existing brake interface

`BrakeLink.tick(fd)` in `DAY 30/src/production_stop/brake_link.py` writes one MAVLink 2 `NAMED_VALUE_INT` on the Owner `fd`. The name is `UGVBRAKE03`. The values are `HOLD` (0), `KEEP` (1), and `RELEASE` (2). `ugv_brake.lua` on the Pixhawk reads that packet and drives SERVO5 and SERVO6. APPLY is the 999 µs pair. RELEASE is the 2000 µs pair.

`OwnerProductionStop.web_brake` in `DAY 31/patches/web-manual-service/payload/production_stop/owner_bridge.py` accepts `BRAKE_APPLY` by latching STOP and returning `REQUESTED`. `MissionBackend._request_apply` currently calls `MockBrakeSink.apply`, which only appends `'APPLY'`.

PWM, `REQUESTED`, and an ACK are not brake position. Completion still requires `pose['brake_physical'] == 'APPLIED'` in `_brake_physical`. Anything else stays `UNKNOWN`.

## Required implementation changes

Do not make these changes in this branch.

1. Keep `LinearMotionController`, the optical pose path, and `VESC_DUTY_LIMIT` unchanged.
2. Let `MissionBackend` take a motion sink and a brake sink. The default stays `MockMotionSink` and `MockBrakeSink`. `activate_isolated_test` continues to require the mock motion sink.
3. Add one Owner method that may publish a forward duty on the existing `fd`, only while STOP is clear, inhibit is clear, the FC heartbeat is fresh, the vehicle is DISARMED from any mode change, ExternalNav TX is off, and the duty is in `(0, 0.02]`. Zero duty is the fail state. No yaw command, no reverse duty, no `SET_MODE`, no ARM.
4. Point the mission brake sink at `OwnerProductionStop.web_brake(..., 'BRAKE_APPLY', ...)`. Keep `command_delivery` as request state. Do not copy PWM into `brake_physical`.
5. Leave `OwnerMission.real_output_enabled` false and leave `configure(real_output=True)` rejected until a separate operator permit exists. `owner_tick` remains the only caller that may pass `fd`.

`OwnerRuntime` and `attach_existing_owner_runtime` already enforce one runtime. Do not construct another.

## Required files

| File | Role |
| --- | --- |
| `DAY 34/patches/linear-motion/linear_controller.py` | Duty source. Do not edit. |
| `DAY 36/stage-c1/mission_backend.py` | `tick`, `MockMotionSink.write`, `MockBrakeSink.apply`, `_request_apply`, `_brake_physical` |
| `DAY 36/stage-d3/owner_mission.py` | `cycle`, `real_output_enabled`, `stop` |
| `DAY 36/stage-d6/owner_runtime.py` | `OwnerRuntime.cycle` |
| `DAY 37/stage-d63/mission_owner_hook.py` | `attach_existing_owner_runtime` |
| `DAY 37/stage-d63/candidate/owner/stop_latch_test/hold_runner.py` | `owner_tick(fd)` |
| `DAY 30/src/production_stop/brake_link.py` | `BrakeLink.tick` |
| `DAY 31/patches/web-manual-service/payload/production_stop/owner_bridge.py` | `web_brake` `BRAKE_APPLY` |
| `DAY 31/patches/web-manual-service/payload/pixhawk/ugv_brake.lua` | Existing brake consumer. Do not edit for this plan. |

## Missing dependencies

- A traction message on the existing Owner link. None exists. `BrakeLink.traction_ready` is false.
- A physical brake observation that is not PWM and not ACK.
- POWER1 confirmed by the operator.
- Pixhawk stable after the reported bootloader incident. Last reported state was MANUAL, DISARMED, STOP latched, PWM 999/999.
- Stage B installed only through its own gates.
- Independent D6.10 acceptance. It is still pending.
- A separate reverse acceptance. It is not part of the first 2 m run.

## Safety prerequisites

STOP latch, inhibit, and admission stay as they are. `OwnerMission.stop` still sets `owner.stop_latch`. Heartbeat loss, FC reboot, owner-link loss, and inhibit still end the mission through `_safety_fault`. The first run does not arm, does not change mode, does not enable ExternalNav TX, and does not turn.

## First 2 m acceptance sequence

After POWER1, a stable Pixhawk, and Stage B:

1. Read-only start. One Owner process, one MAVLink link, DISARMED, MANUAL, STOP latched, ExternalNav TX off.
2. Confirm the mission runtime is the attached one and both sinks are still the mocks.
3. Operator observes both brakes. Record that observation separately from PWM.
4. Clear STOP only by the existing reset procedure. Do not clear it from mission config.
5. With a new operator permit, run HOME → TARGET only. Forward duty at most 0.02. No return leg and no yaw command.
6. STOP or inhibit must zero duty and request APPLY on the existing brake path.
7. The run is complete only if the vehicle is stopped and `brake_physical` is `APPLIED`. Otherwise the result stays unconfirmed.
8. No automatic restart.

LIVE MISSION stays BLOCKED until that permit exists.

## DAY 37 backup

`backup/ugv-day37-20261208-cursor` is `ac95dd1191a29bbd26c7805cf558c71c0c8c2633` on origin. Main is `da29dd7d69333b7055c2aa26d1040a291973d80e`. The checkpoint was not recreated.
