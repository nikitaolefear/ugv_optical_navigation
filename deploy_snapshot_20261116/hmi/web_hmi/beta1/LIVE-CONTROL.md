# LIVE_CONTROL Backend contract for Cursor №1

This local profile has no bound physical Owner channel. It is not a deployment
profile for the Pi. `LIVE`, `DEMO` and `LIVE_READONLY` retain their existing
semantics; do not run this profile against the DEMO or observation data store.

Authenticated `GET /api/beta1/state` exposes `transport: "LIVE_CONTROL"`,
`handshake.backend_ready`, `handshake.owner_ready`,
`deployment.live_control_ready`, `motion_ready`,
`protective_command_available`, and `command_permissions[action]` with
`allowed` and `reason`. Missing fields never authorize a command.

STOP and DISARM are governed by the protective channel, not `motion_ready`.
Currently both permissions are false because there is no approved channel
in this profile. `POST /api/beta1/commands` returns HTTP 503 with
`error.code: "protective_channel_unavailable"` for those two actions and
`independent_stop_required: true`. Other listed commands return
`physical_admission_unavailable`. The receipt is `stage: "refused"`,
`delivered: false`, `ack: null`, `physical_execution: null`. Refusals do not
allocate a command ID or enqueue work; repeating one cannot reach an Owner.
Do not treat HTTP receipt, read-only telemetry, or backend readiness as
physical acknowledgement.

The Operator UI should surface the independent emergency stop when protective
delivery is unavailable. Do not bind STOP or DISARM to the motion handshake
once a separate validated protective route exists.

Owner ingress/egress, enrollment, movement, engineering and mission mutations
remain blocked. The physical 0 → 2 → 0 m mission is not executable here.
Future physical integration must validate actual delivery and measured
standstill before direction reversal; UNKNOWN is not standstill.
