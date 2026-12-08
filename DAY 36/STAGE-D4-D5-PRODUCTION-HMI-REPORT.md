# DAY 36 — Stage D4/D5 production HMI

**Branch:** `feature/ugv-day36-stage-d4-d5-production-hmi`  
**Base:** Stage D3 `dc3e55940901d1801db3aeefe092f0940d034c4b`  
**LIVE MISSION:** BLOCKED. The candidate has no physical output.

The mission section is a candidate of the existing WEB HMI page, not a new server and not a second Owner. `deploy_snapshot_20261116/hmi/web_hmi/templates/index.html` is unchanged. The candidate page is that file plus `{% include 'mission_section.html' %}` and `/static/mission_hmi.js`. The script calls the existing `hmiFetch` from `account.js`, which already sends `X-CSRF-Token`. It does not keep its own phase machine. The server view is the only text source.

`register(app, desk)` attaches `/api/mission/*` to the Flask app the caller already has. The desk holds one existing `OwnerMission`. Prepare, confirm, start, cancel, and stop call that object. Start is admitted only after a server token bound to the mission id and a 15 s expiry. A poll older than 1.5 s, a revoked admission, a latched STOP, a lost link, or a reconnect blocks start. Restoring the link does not resume and does not keep the old token. Reload reads the same server mission.

STOP has no extra confirmation. It sets the existing Owner `stop_latch` and calls `MissionBackend.stop()`. There is no new STOP RESET. If the link is down, the tablet reports `STOP з планшета недоступний` and does not claim a stop. An ACK does not change the physical brake line.

Three lines stay separate. A is HOME → TARGET 2 м, prepared for a later physical acceptance, with physical start blocked. B is TARGET → HOME and stays BLOCKED. C is HOME → TARGET → HOME in one start and stays BLOCKED. Posting B or C does not change waypoints `[0.0, 2.0, 0.0]`. Reaching TARGET, a zero duty, or an operator record does not show the mission as completed. The return line stays `Повернення заблоковано`.

The operator record stores mission id, checkpoint, server time, left brake, right brake, observed position, fault note, and whether that Owner/FC session still matches. It does not set `brake_physical`, `movement_allowed`, or the latch, and it does not clear inhibit, arm, release, or allow reverse. A later brake command, PWM change, link loss, or FC reboot makes the record not current. Physical brakes stay `UNKNOWN`.

The mission view does not add X/Y/YAW, duty, marker id, MAVLink, or EKF. The older DEMO and read-only blocks on the production page are unchanged and still show their own fields.

Hardware flags in a request are rejected. `real_launch` stays false. Outputs stay `MockMotionSink` and `MockBrakeSink`. No serial, MAVLink, camera, or TX path is opened.

Tests: `python "DAY 36/stage-d4/test_hmi_mission.py"` — 12 OK. MissionBackend, the C4 panel, D1/D2, D3, and the Stage B package were not modified, so those suites were not re-run. Stage B zip SHA256 remains `CFA7B0C66730C1FBBEA82BF9AF1A8268A2CA721E209DF56DDFA7243ED876AFAF`.

Not installed. The live `app.py` permission map does not yet list the mission endpoints, so its existing `authorize()` would reject them until that map is updated at installation. nginx, TLS, certificates, IP, and the rover network were not changed. POWER1 and hardware acceptance remain pending.
