# DAY 41 — PHYSICAL BRAKE OPERATOR CARD

**PHYSICAL BRAKE ACCEPTANCE — NOT RUN.** Do not perform these steps in the preparation task. PWM is a command indication. The operator records the physical position of each mechanism.

Admission, all required before step 1: signed time, operator present, rover fixed, VESC C and D visibly disconnected, VESC ±2% unchanged, both mechanisms visible, independent frontal STOP in reach, zone clear, full FC readback PASS, WEB MANUAL service admitted, tablet status without an unexplained RELEASE blocker.

| Step | Command | Expected result | PASS | FAIL / ABORT |
|---|---|---|---|---|
| 0 Admission | Operator signs the prerequisites. No brake command yet. | All admission facts true. | Every fact recorded. | Any missing fact. Do not start. |
| 1 Left and right, initial | Tablet `ЗАТИСНУТИ · APPLY`. | Screen `ЗАТИСНУТО`. | Left clamped and right clamped, recorded separately. | Either side not clamped. ABORT if isolation or STOP is in doubt. |
| 2 Cycle, twice | One `ВІДПУСТИТИ · RELEASE`, then `APPLY`. Repeat once. | `ВІДПУЩЕНО`, then `ЗАТИСНУТО`. | Each side follows the command. Record clamp time for L and for R. | One side does not follow, or L and R differ. ABORT on motion. |
| 3 Hold over 15 s | RELEASE and hold more than 15 s, then APPLY. | Both stay released for the interval, then both clamp. | Times and both sides recorded. | Early clamp, partial clamp, or motion. |
| 4 Tablet STOP | During RELEASE, press `APPLY`. | `ЗАТИСНУТО`. | Left clamped and right clamped. | Either side stays released. |
| 5 Independent STOP | If APPLY does not clamp both sides, use the frontal STOP. | Both mechanisms clamped. | STOP was reachable and both sides clamped. | STOP unavailable or a side not clamped. |
| 6 Wi-Fi loss | RELEASE, disable tablet Wi-Fi, then restore it and sign in again. | Brakes clamp on loss. After reconnect the command stays `ЗАТИСНУТО`. | No automatic RELEASE. Both sides clamped. | A brake stays released, or RELEASE returns without a press. |
| 7 Browser close | RELEASE, close the browser, open it and sign in. | Physical clamp. No RELEASE on login. | Both sides clamped. | Automatic RELEASE or a side still released. |
| 8 Final safe state | End in APPLY. Leave STOP, inhibit, HOLD/DISARMED and C/D isolation. | No active RELEASE permission. | L and R clamped, movement blocked, ExternalNav OFF/0. | Any final fact unconfirmed. Keep the physical protections. |
| 9 HOLD-only return | Only under the return procedure in the WEB MANUAL runbook. | HOLD-only profile and `BRAKE_SERVICE_REQUIRED`. | Fresh readback shows service 0 and apply-only 1, both brakes clamped. | Profile or physical clamp not confirmed. Do not continue. |

ABORT: motion, lost isolation, lost fixation, lost STOP, brake mismatch, ARM, stale heartbeat, or loss of control. APPLY, frontal STOP if needed, confirm both mechanisms, keep the rover fixed, and do not resume without a new admission. Do not use STOP RESET to continue the test.
