# CURSOR | DAY 32

# Offline patch candidate — FC reboot safety serial

**Status:** offline READY for review · **NOT installed** · no Pi write

## Defect

Owner may keep the same PID across Pixhawk reboot (Day 31: PID 11354).  
`heartbeat_safety_serial` currently advances on ARM bit, heartbeat **gap > timeout**, or USB disconnect — **not** on `time_boot_ms` regression alone. Soft/fast reconnect can leave WEB MANUAL leases theoretically bound to a pre-reboot epoch if gap ≤ timeout.

Stage A `--brake-hold-only` cannot auto-RELEASE, but Stage B WEB MANUAL should still invalidate leases on FC reboot explicitly.

## Minimal change

1. Ship `fc_boot_guard.note_boot_ms`.
2. In Owner `pixhawk_telemetry.Reader.ingest` (HEARTBEAT, optional SYSTEM_TIME): if `note_boot_ms(...)` → `heartbeat_safety_serial += 1` and invoke existing `owner_lost` / cache clear path.
3. **Do not** auto SET_MODE HOLD, RELEASE, TX, or mission resume.

## Tests

```text
python -m unittest test_fc_boot_guard.py
```

## Install

Only Codex after separate review/permit. Cursor does not install.

КІНЕЦЬ
