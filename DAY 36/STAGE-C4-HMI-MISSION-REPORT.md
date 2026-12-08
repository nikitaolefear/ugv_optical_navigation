# DAY 36 — Stage C4 HMI mission control

**Branch:** `feature/ugv-day36-stage-c4-hmi-mission`  
**Base:** Stage C3 `57b1693c257e9d26b0421ef16f929349f6d483ac`  
**LIVE MISSION:** BLOCKED. The local page is loopback-only and drives `MockMotionSink` / `MockBrakeSink`.

The tablet section «Автономне завдання» shows one route, HOME → TARGET 2 м → HOME, without a route editor. The browser renders the server view and does not keep its own phase machine. Ukrainian labels come from `mission_view.py`.

Prepare does not move. START needs a logged-in session, a fresh poll, and a server confirmation that expires after 15 s. The permit is the existing isolated-test admission, not a production admission. `real_launch` stays false. A second START does not open another mission. STOP sets the Owner latch and calls the existing `MissionBackend.stop()`. ACK, delivery, stillness and brakes are separate lines. Unconfirmed brakes stay `UNKNOWN`, not APPLY or RELEASE.

`REVERSE_BLOCKED_PENDING_ACCEPTANCE` is shown in red. The phase stays «Очікування зупинки». The screen does not say the full route was completed and does not show «Повернення до HOME».

A lost link blocks START and says STOP is unavailable from the tablet. Reload reads the same server mission. Restoring the link does not resume it.

Operator text has no X/Y/YAW, duty, ArUco id, MAVLink or EKF. Screenshots are 1280×800, the Sigma A1035 landscape size.

Tests: `python "DAY 36/stage-c4/test_mission_hmi.py"` — 12 OK. MissionBackend was not changed, so C1/C2/C3 behavior is unchanged.

Stage B zip was not modified and was not installed.
