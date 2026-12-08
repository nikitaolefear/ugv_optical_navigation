# DAY 37 daily report — final append

Date: 08.12.2026.

No further development, retest, or audit was run for this closeout. Main was not moved.

## Software

D6.10 candidate `579595160013dd949bf25b52571f5873ee9bacd6` is on `feature/ugv-day37-stage-d610-final-fixes`. Cursor targeted acceptance: PASS. Overall acceptance: PARTIAL.

Package `DAY 37/stage-d610/ugv-stage-cd-d610.zip`, 147982 bytes, SHA256 `8f682d08237654423fed5e46efa5b15c723aabc0ec28ff416026efa6672ee446`.

D6.9 independent result remains FAIL at `42a388957d6b4de6b8676f6f405207011de0f5ab`. Integration remains prepared and unmerged at `b58c025f89b5b7453a05a734441d6294cd6058d4`. Main remains `da29dd7d69333b7055c2aa26d1040a291973d80e`.

Checkpoint branch: `backup/ugv-day37-20261208-cursor`. The feature and fix branches were left in place. Nothing was force-pushed.

## Still open

- Unconfirmed workspace file after `after_open_before_token`.
- Unconfirmed empty directory after `mkdir_before_token`.
- Mission status HTTP 404 on the stand; mission desk was not attached.
- `disarm_control/engine.py` missing from the baseline dump; the stand used a partial substitute.
- New `disarm.js` needs an independent check against the existing protocol and the Stage A artifact.
- Independent D6.10 acceptance PENDING.
- Main integration PENDING.

## Machine, last Codex report, not remeasured

Owner PID 963, NRestarts 0. Pixhawk MANUAL, DISARMED. STOP latch active. Brake PWM 999/999. Physical brakes UNKNOWN. ExternalNav TX OFF. Optical VALID_POSE. USB over-current and Pixhawk bootloader incident reported. POWER1 PENDING. Disk 2.67 GiB free, 91% used; the refill cause is not confirmed. Post-reboot recovery BLOCKED. Previous 35-minute HOLD FAIL. Operator shutdown readiness UNKNOWN.

## Private copies

Already on Windows under `C:\Users\user\Documents\UGV-Day37-secure-20261208\`: Pi backup migration, WSL acceptance logs, D6.6 independent logs, D6.8 logs, D6.9 logs, and D6.10 logs. Stage B baseline remains at `C:\Users\user\Documents\UGV-Day36-secure-20261207\pi-baseline`. No second copy was made. Nothing private was uploaded. No new archive was created on the Pi.

## DAY 38

POWER1 confirmation, read-only startup, disk diagnosis without unauthorized deletion, post-POWER1 sample and 5-minute watch, a separate decision for 35-minute HOLD, independent D6.10 review, then integration and live installation only after the operator allows them.

LIVE INSTALLATION BLOCKED. LIVE MISSION BLOCKED. Raspberry Pi, Pixhawk, and VESC were not modified in this closeout.
