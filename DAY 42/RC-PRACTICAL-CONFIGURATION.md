# DAY 42 — RC PRACTICAL CONFIGURATION

Read-only. No PARAM_SET, ARM, movement, RELEASE, STOP RESET, or safety bypass.
USB/HOLD acceptance and general audits were not repeated.

Baseline: `d0e58f5b2ff6ecdfc178db81be97e268e79bd227`.
Branch: `feature/ugv-day42-rc-practical-configuration`.

Operator admitted the exclusive read-only window after confirming platform
fixation, VESC C/D isolation, both brakes physically clamped, independent STOP
in reach, and operator presence. `sudo -v` was refreshed in the operator SSH
terminal. `sudo -n true` then passed.

## Readback

Tool: `DAY 42/rc_parameter_readback.py`. It reuses the accepted exclusive
serial, Owner stop, socket guard, restore, and 60 s observe path. It sends only
`PARAM_REQUEST_READ`.

- Boot `a4172e74-6f6b-43ab-b707-b104b6d91696`
- Owner 20185 → 65063
- Source 1/1, 92/92 parameters, missing none
- `READBACK_PASS`, `POST_RESTORE_60S_PASS`, exit 0
- Window 12:25:48–12:27:02 UTC, runtime 73.840 s

Windows evidence: `C:\Users\user\Documents\UGV-Day42-secure-20261213\rc-config\`

| File | SHA256 |
| --- | --- |
| `rc-parameter-readback.txt` | `accd86c2de5c2441f5d14b30e48356f4c02555c45ab9df4eeb97e606d6de1bbe` |
| `preflight-owner-get.json` | `830e0b5bef1ea52427666c7928c99296ca4debdbbee96c0529badd961735829c1` |
| `post-restore-owner-get.json` | `29918c618b87d6f05b8d89f3720e40dd760fa96995c787727b2408ccc2d17b54` |

## HOLD → MANUAL cause

The change is the RC mode map, not a SET_MODE from Owner.

Live values:

- `MODE_CH=6`
- CH6 = 999 µs
- Rover MODE1 band is 910–1230 µs
- `MODE1=0` = Manual
- `MODE2`–`MODE5=4` = Hold
- `MODE6=10` = Auto
- `INITIAL_MODE=0` = Manual
- `FS_ACTION=0` = Nothing

When ELRS became healthy, Pixhawk evaluated CH6=999 as MODE1 and selected
Manual. That overrode the earlier HOLD. Owner did not send SET_MODE. Failsafe
did not write the mode. `FS_ACTION=0` does not change mode.

HOLD cannot stay selected while CH6 remains in the MODE1 band and `MODE1=0`.
A later SET_MODE HOLD would be overwritten by the same RC map.

## Parameter table

No value was written. Required values are the next admitted configuration.

| Parameter | Current value | Required value | Purpose |
| --- | --- | --- | --- |
| `RCMAP_ROLL` | 1 | 1 | Steering stays on CH1. First linear test still forbids turns. |
| `RCMAP_PITCH` | 2 | 2 | Unused Rover pitch map. Leave unchanged. |
| `RCMAP_THROTTLE` | 3 | 3 | CH3 is throttle. Live CH3=1496. |
| `RCMAP_YAW` | 4 | 4 | Yaw map. First linear test still forbids turns. |
| `RC3_MIN` / `RC3_MAX` | 1000 / 2000 | 1000 / 2000 | Throttle endpoints. |
| `RC3_TRIM` / `RC3_DZ` | 1500 / 30 | 1500 / 30 | CH3=1496 is inside trim±DZ. Neutral is consistent, not a stick test. |
| `RC3_REVERSED` | 0 | 0 | Do not reverse throttle without a separate admission. |
| `MODE_CH` | 6 | 6 | Mode switch on CH6. Keep it off brake CH8. |
| `MODE1` | 0 Manual | 4 Hold | CH6=999 is the MODE1 band. Current Manual on that band removes HOLD. |
| `MODE2` | 4 Hold | 0 Manual after a later Manual admission | One deliberate switch position for practical Manual. Until then keep 4 Hold. |
| `MODE3` | 4 Hold | 4 Hold | HOLD position. |
| `MODE4` | 4 Hold | 4 Hold | HOLD position. |
| `MODE5` | 4 Hold | 4 Hold | HOLD position. |
| `MODE6` | 10 Auto | 4 Hold | Keep Auto off the mode switch for first manual work. |
| `INITIAL_MODE` | 0 Manual | 4 Hold | Boot into Hold. |
| `FS_THR_ENABLE` | 1 | 1 | Detect RC/throttle failsafe. |
| `FS_THR_VALUE` | 910 | 910 | Failsafe if throttle PWM stays below 910. |
| `FS_TIMEOUT` | 1.5 | 1.5 | Failsafe persist time, seconds. |
| `FS_ACTION` | 0 Nothing | 2 Hold | RC loss must enter Hold. Current value does nothing. |
| `FS_OPTIONS` | 0 | 0 | Leave unchanged. |
| `FS_GCS_ENABLE` | 0 | 0 until a separate GCS-failsafe admission | RC loss uses throttle failsafe, not GCS. |
| `RC_OPTIONS` | 34 | 34 | Bit value 2 ignores MAVLink RC override. Keep set. |
| `RC_PROTOCOLS` | 1 | 1 | Leave the current RC protocol mask. |
| `RC_OVERRIDE_TIME` | 3 | 3 | Leave the current override timeout. Ignore-override remains the live block. |
| `RC5_OPTION` | 153 | 153 | CH5 is ARM/DISARM. Live CH5=999 is the low/disarm side. |
| `RC6_OPTION` | 0 | 0 | CH6 remains the mode channel, not an aux function. |
| `RC8_OPTION` | 0 | 0 | CH8 stays unused by aux. Brake path is HOLD-only. |
| `MOT_PWM_TYPE` | 0 | 0 | Normal PWM motor output. |
| `MOT_PWM_FREQ` | 16 | 16 | Leave the current motor PWM frequency. |
| `SERVO1_FUNCTION` | 74 | 74 | Left throttle output. |
| `SERVO2_FUNCTION` | 73 | 73 | Steering output. First linear test still forbids turns. |
| `SERVO3_FUNCTION` | 74 | 74 | Throttle output. |
| `SERVO4_FUNCTION` | 74 | 74 | Throttle output. |
| `SERVO5_FUNCTION` | 94 | 94 | Left brake Lua output. |
| `SERVO6_FUNCTION` | 95 | 95 | Right brake Lua output. |
| `MOT_THR_MIN` | 6 | 0 | Must not exceed the later 2% cap. |
| `MOT_THR_MAX` | 100 | 2 | Native MANUAL currently allows 100%. First manual cap is 2%. |
| `MOT_SLEWRATE` | 100 | 100 | Leave unchanged until a separate motion admission. |
| `CRUISE_SPEED` | 2.0 | 2.0 | Auto/cruise only. Not the MANUAL stick cap. |
| `CRUISE_THROTTLE` | 50 | 50 | Auto/cruise only. |
| `UGVB_APPLY_ONLY` | 1 | 1 | HOLD-only brake profile. |
| `UGVB_SERVICE` | 0 | 0 | HOLD-only brake profile. |
| `UGVB_CH_APPLY` / `UGVB_CH_RELEASE` | 999 / 2000 | 999 / 2000 | Brake endpoints. |

RC calibration readback, left unchanged:

| Channel | MIN | MAX | TRIM | DZ | REVERSED | OPTION |
| --- | --- | --- | --- | --- | --- | --- |
| RC1 | 988 | 2011 | 1500 | 30 | 0 | 0 |
| RC2 | 988 | 2011 | 1500 | 0 | 0 | 0 |
| RC3 | 1000 | 2000 | 1500 | 30 | 0 | 0 |
| RC4 | 988 | 1861 | 1500 | 30 | 0 | 0 |
| RC5 | 999 | 2000 | 999 | 0 | 0 | 153 |
| RC6 | 999 | 2000 | 999 | 0 | 0 | 0 |
| RC7 | 999 | 2000 | 999 | 0 | 0 | 0 |
| RC8 | 999 | 2000 | 999 | 0 | 0 | 0 |

Live sticks: CH1=1500, CH2=1500, CH3=1496, CH4=1500, CH5=999, CH6=999.

## Manual traction limit, STOP, RC loss

Manual traction limit:

1. Keep VESC C/D isolated until a separate motion admission.
2. After a separate PARAM_SET admission, set `MOT_THR_MAX=2` and `MOT_THR_MIN=0`.
3. Keep CH3 inside trim±DZ until that admission. Live CH3=1496 is already inside DZ.
4. Native MANUAL is not the DAY42 milliduty path. `MOT_THR_MAX=100` is the current live cap.
5. Practical Manual later requires CH6 in the admitted Manual band. With the required map, that band is MODE2 after `MODE2=0`. CH6=999 then stays Hold.

STOP:

1. Keep STOP latched. Do not STOP RESET.
2. GPIO17 remains the front STOP bumper. Owner APPLY remains the brake command.
3. PWM 999/999 is a command, not mechanical proof. Operator clamp confirmation stays required.
4. Brake Lua does not intercept native MANUAL throttle. C/D isolation is the current physical traction block.

RC loss:

1. Keep `FS_THR_ENABLE=1`, `FS_THR_VALUE=910`, `FS_TIMEOUT=1.5`.
2. After a separate PARAM_SET admission, set `FS_ACTION=2` so failsafe enters Hold.
3. After failsafe, no automatic resume. The operator must reselect the mode.
4. Do not cut RF in this task. Loss reaction is configured, not live-tested here.
5. Keep `RC_OPTIONS=34` so MAVLink override stays blocked.
6. Keep CH5 low. `RC5_OPTION=153` can ARM if that switch goes high.

## Restore

Accepted exclusive restore returned the HOLD-only Owner. Post-restore 60 s PASS.

Current protected state:

- MANUAL / DISARMED
- STOP latched
- trusted inhibit present
- movement blocked
- RESET unavailable
- PWM 999/999 fresh, brake command APPLY
- ExternalNav TX off, sent 0
- sole serial owner 65063
- NRestarts 0
- RC still healthy, CH3=1496, CH5=999, CH6=999

HOLD was not restored. SET_MODE was not admitted. With the current mode map,
HOLD would not stick while CH6=999 and `MODE1=0`. The restored protected state
is MANUAL/DISARMED with STOP, inhibit, and movement blocked. HOLD can persist
with RC present only after `MODE1=4`, or after the operator parks CH6 in a
current HOLD band. Both of those steps need a separate admission.

## Not done

- No parameter write.
- No HOLD transition.
- No ARM, RELEASE, or motion.
- No RF-loss test.
- Physical brake acceptance remains NOT RUN.

RC CONFIGURATION READBACK: PASS.

PARAMETER WRITES: NONE.

LIVE MOTION: BLOCKED.
