# LIVE_READONLY telemetry contract for Cursor №1

`telemetry.speed_mps` is a measured number (including zero) or `null` when
unknown. `stopped=false` with `null` means stationary motion is not confirmed;
it does not assert motion. Neither field grants movement. Use
`telemetry.data.safety.stop` for the physical STOP indicator. DEMO requires
numeric speed as before.

`telemetry.data.esc.channels` contains selected-autopilot MAVLink ESC readings
with `id`, `source`, `unit`, `voltage_v`, `age_ms`, and `fresh`. Render readings
only while the enclosing telemetry and the entry are fresh. Optional fields
are `current_a`, `rpm`, and `temperature_c`; absent or null means UNKNOWN.
Stale readings are hidden. Duty and fault are not inferred.
ESC IDs are not VESC C/D assignments, and ESC voltage is not battery voltage.

Future physical BMS providers may supply `data.bms` on the existing authenticated
Owner frame with `ts_ms` (measurement timestamp), `physical: true`,
`transport: "CAN" | "BLUETOOTH"`, and finite `voltage_v`, `current_a`,
`soc_pct`, `temp_c` values where confirmed. The Backend publishes
`telemetry.data.bms` with `UNKNOWN`, `STALE`, or `FRESH`, hiding stale values.
No provider, discovery, CAN write, Bluetooth connection, or fallback into
`power.battery` is enabled by this contract.
