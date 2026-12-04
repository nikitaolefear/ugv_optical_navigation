# Patch: WEB RELEASE FAIL 18:05 (Lua RC gate + HMI confirm + recorder)

Offline only until approved.

## Payload
- `payload/pixhawk/ugv_brake.lua` — WEB direct without RC/CH3 gates
- `payload/frontend/brakes.js` — no confirm for WEB; APPLY immediate
- Recorder: see `DAY 30/web_no_elrs_physical_cycle.py`

## Invariants kept
lease 350 ms · absolute WEB window 15 s · STOP/APPLY · inhibit · no auto re-RELEASE · armed clamps WEB
