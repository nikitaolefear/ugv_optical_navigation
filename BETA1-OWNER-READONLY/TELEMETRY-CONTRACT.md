# LIVE_READONLY telemetry contract for Cursor №1

`telemetry.speed_mps` is a measured number (including zero) or `null` when
unknown. `stopped=false` with `null` means stationary motion is not confirmed;
it does not assert motion. Neither field grants movement. Use
`telemetry.data.safety.stop` for the physical STOP indicator. DEMO requires
numeric speed as before.

`telemetry.data.esc.channels` contains selected-autopilot MAVLink ESC readings
with `id`, `source`, `unit`, `voltage_v`, `age_ms`, and `fresh`. Render readings
only while the enclosing telemetry and the entry are fresh. Stale entries have
null voltage. The observed GET schema exports ESC voltage only; unmapped
current, RPM, temperature, duty and fault must not be inferred.
ESC IDs are not VESC C/D assignments, and ESC voltage is not battery voltage.
