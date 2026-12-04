# DAY 36 — Handover / continuation point

**From:** DAY 35 FINAL closeout — 2026-12-04  
**Development trunk:** `main` (accepted DAY 34/35 results integrated)  
**Do not** treat `main` tip as a new accepted Stage B SHA without separate acceptance.

---

## 1. Current status

| Item | Status |
|---|---|
| Stage B SOFTWARE ACCEPTANCE | **PASS** |
| Final source package | **READY** (`ugv-stage-b-final-source-9f84da1.zip`) |
| Package SHA256 | `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf` (147639 B) |
| Accepted Stage B SHA | `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` |
| Stage B pin (pre-socket-final) | `58236aa3f0f9617b8a7638d08e29a661df0b56cf` |
| Pi-side staged bundle | **PENDING** |
| Camera | **PASS** |
| Optical localization (standalone) | **PASS** |
| Absolute accuracy | **PASS** (X/Y/YAW gates) |
| Calculated route visibility | **PASS** (geometric) |
| Physical optical 2 m | **PENDING** |
| USB / Pixhawk stability | **FAIL** (35-min HOLD) |
| POWER1 | **expected / not installed** |
| Live Stage B installation | **BLOCKED** |

Operator decision (DAY 35): X/Y/YAW coordinates are for internal navigation and diagnostics; **do not** expose numeric X/Y/YAW on the operator UI.

---

## 2. Key artifacts

| Artifact | Location |
|---|---|
| Final Stage B package | `DAY 35/stage-b-final-package/` |
| Stage B SUMS / manifest | `DAY 33/STAGE-B-SHA256SUMS`, `DAY 33/FILE-MANIFEST.json` |
| Absolute accuracy | `DAY 35/OPTICAL-ABSOLUTE-ACCURACY-REPORT.md` + `optical-standalone/absolute_comparison.json` |
| Route visibility | `DAY 35/OPTICAL-ROUTE-VISIBILITY-REPORT.md` |
| OPTICAL-2M-CARD | `DAY 34/prep/OPTICAL-2M-CARD.json` |
| Install / rollback | `DAY 35/STAGE-B-INSTALLATION-RUNBOOK.md`, Day 31 install docs |
| Private Windows backup | `C:\Users\user\Documents\UGV-Day35-secure-20261204\` |
| Git backup branch | `backup/ugv-day35-20261204-cursor` |
| Pre-integration main | `backup/ugv-day35-pre-main-integration` @ `69e4eec…` |

---

## 3. Remaining blockers

1. **USB / Pixhawk disconnects** during long HOLD — blocks live install acceptance.
2. **POWER1** not yet available / installed — power path unstable.
3. **Physical optical 2 m** not executed (safety / admission pending).
4. **Pi-side staged bundle** not formed.
5. **Live Stage B install** blocked until power/USB/HOLD gates clear.
6. Marker-map independent tape verification still **UNKNOWN** (absolute pose PASS only).

---

## 4. DAY 36 practical sequence (no software re-audit without defect)

1. Power-on state check (read-only) after vehicle wake.
2. Practical optical 2 m **without** motor traction — separate admission + safe scenario.
3. Install POWER1 when received.
4. Re-check power / USB stability.
5. Re-run 35-min HOLD acceptance after defect mitigation.
6. Form Pi-side staged bundle from accepted package.
7. Stage B live install — **separate admission only**.
8. Physical brake acceptance.
9. Integrated optical trial.
10. First autonomous straight forward/back **without** turn — separate admission.

Constraints carry forward: no ARM/RELEASE/motion without admission; ExternalNav TX OFF until admitted; do not alter safety interlocks, ArUco, ExternalNav, EKF3, HMI, VESC ±2%, Lua, or accepted Stage B payload without new acceptance.

---

## 5. Do not repeat

Completed software audits, socket-fix Linux lifecycle suite, optical absolute accuracy, and calculated route visibility — **do not re-run** unless a new defect appears.
