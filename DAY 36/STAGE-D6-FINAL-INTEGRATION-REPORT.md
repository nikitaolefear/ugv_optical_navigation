# DAY 36 — Stage D6.1/D6.2 final integration

**Branch:** `feature/ugv-day36-stage-d6-final-integration`  
**Base:** Stage D4/D5 `7434ac36b6359b8bff74fcf1be0f7654d0bc754d`  
**LIVE MISSION:** BLOCKED. The candidate has no physical output.

The mission routes are mounted by the existing HMI `create_app`. `route_permissions` maps `mission_status` to `status.view` and every mission POST to `demo.control`. Those names are already in the closed permission set. `authorize()` still checks the session, the role, `X-CSRF-Token`, Origin, and `Sec-Fetch-Site` before the mission guard. An observer can read status and cannot prepare. A telemetry-only session cannot read the mission. A cross-site fetch and a foreign Origin are rejected. No wildcard permission was added.

`OwnerRuntime` is one cycle on the Owner, telemetry cache, and optical pipeline the caller already has. It constructs one `OwnerMission` and therefore one `MissionBackend`. A second runtime on the same Owner is rejected. `cycle()` is the optical pose plus ATTITUDE path into D1/D2 and the backend. `lose_ipc()` revokes the admission. `reconnect()` does not resume. `close()` sets the existing STOP latch, clears the admission, and refuses another cycle.

The HMI reads that same runtime. Prepare, confirm, start, cancel, stop, and the operator record stay on the server. Reaching TARGET does not complete the mission. Scenario B and scenario C stay BLOCKED. Physical brakes stay UNKNOWN. An operator record does not set `movement_allowed` or clear the latch. Outputs stay `MockMotionSink` and `MockBrakeSink`.

Tests: `python "DAY 36/stage-d6/test_integrated_app.py"` — 6 OK. The factory under test is the existing `create_app` with the mission mount, not a separate Flask app. MissionBackend, C4, D1/D2, D3, D4/D5, and the Stage B package were not modified, so those suites were not re-run.

The pinned Stage B file `/opt/ugv-disarm/package/auth/web_hmi/app.py` (`7eb621d2…`) is not in this workspace. The candidate is built from `deploy_snapshot_20261116/hmi/web_hmi/app.py` (`93f2185d…`). `hold_runner.py` in the repo matches the Stage B original `554a77f4…` and was not edited. The install package is not built. POWER1 and hardware acceptance remain pending.
