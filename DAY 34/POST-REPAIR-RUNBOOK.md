# DAY 34 — Post-repair → first autonomous motion (software prep)

**Pin Stage B:** `58236aa` (do not modify).  
**VESC limit:** ±2% (unchanged).  
**This package does not install on Pi or enable actuators.**

## After operator finishes Pixhawk power repair

Execute in order. Each step uses **existing** tools.

| # | Operation | Tool / path | Output needed before next |
|---|---|---|---|
| 1 | Physical re-confirm | `DAY 34/prep/vendor/integration/POST-HARDWARE-RECOVERY.md` §§1–2 | VESC C/D isolated, APPLY L/R, STOP |
| 2 | USB / Owner / heartbeat | same §§3–6; read-only SSH | One Pixhawk, Owner owns serial, DISARMED |
| 3 | APPLY-only readback | §7 + `check_hold_only.py` | `UGVB_APPLY_ONLY=1`, `SERVICE=0` |
| 4 | HOLD-only Stage A | `vendor/hold-only-recovery/check_hold_only.py` + Codex `PRACTICAL-START` | `ready=true` |
| 5 | One HOLD (if needed) | separate admission | HOLD confirmed |
| 6 | Stability sample | `DAY 31/integration/hold_stability_recorder.py` | PASS window per admission — **DONE 2026-12-03** see `POST-REPAIR-5MIN-REPORT.md` (PASS) |
| 7 | Lua / param service window | existing readback/Lua installers (Codex) | SHA match; no Stage B rewrite |
| 8 | Stage B install | `bundle.py` @ pin `58236aa` / `STAGE-B-SHA256SUMS` | install PASS; still APPLY-only |
| 9 | Optical 2 m observe | `prep/OPTICAL-2M-CARD.json` + `vendor/manual-2m/analyze_manual_2m.py` | `SECTION_CANDIDATE` or FAIL |
| 10 | Linear DEMO dry-run | `prep/linear_2m_route.py` + HMI `UGV_LINEAR_DEMO=1` | gated duty=0 until locks clear |
| 11 | First gated motion | **separate** operator admission | only then any real traction |

## Software already prepared offline

- Inventory + verify: `python DAY 34/prep/verify_prep.py`
- Optical card: `python DAY 34/prep/optical_2m_card.py`
- Linear 0→2→0 prep: `python DAY 34/prep/linear_2m_route.py`
- Motion gate (keeps STOP/TX/ARM locks): `prep/motion_gate.py`
- Along-track metres: `prep/along_track.py` (= existing analyze projection)

## Remaining after parts swap (cannot pre-do)

1. Physical repair + new brake APPLY confirm.  
2. Live USB/Owner/heartbeat/readback.  
3. Live `check_hold_only` / Stage A.  
4. Admitted HOLD + stability recorder window.  
5. Live Stage B apply on Pi baseline.  
6. Live optical 2 m roll + analyze.  
7. Separate admission for any real FORWARD/REVERSE under ±2%.
