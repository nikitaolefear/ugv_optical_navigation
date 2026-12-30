# LIVE_CONTROL Backend contract · 29.6

Standard Backend profile. Transport is Gateway LIVE 29.4 to the existing Owner.
No isolated test app is the deliverable. ACK and IPC `ok:true` are not physical execution.

Authenticated `GET /api/beta1/state` exposes `transport: "LIVE_CONTROL"`,
`handshake.backend_ready`, `handshake.owner_ready`, `motion_ready`,
`protective_command_available`, `command_permissions`, and `authenticated_role`.

Observer may read. Observer writes are forbidden.
Operator library writes (`/missions`, `/plan`, `/defaults`) do not require `motion_ready`.
Motion commands stay fail-closed until `BETA1_LIVE_COMMANDS=1` and Gateway LIVE admission.
STOP/DISARM require `BETA1_LIVE_PROTECTIVE=1`.

Lost IPC replies are not retried. `physical_execution` stays `null`.
