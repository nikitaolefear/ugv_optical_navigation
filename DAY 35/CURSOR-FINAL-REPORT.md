# ЗВІТ CURSOR | DAY 35 FINAL — 04.12.2026

- Original main SHA: `69e4eec71db3a28427c5c1b738226d2e14569c47`
- Final main SHA: `649f46abebff7bb5b3b8c2f37c72212a66fbc50c` (authoritative tip is `origin/main` after this verification commit lands)
- Main integration: **PASS**
- Origin/main verification: **PASS** at backup push (`649f46abebff7bb5b3b8c2f37c72212a66fbc50c`); re-confirm with `git rev-parse origin/main`
- Accepted Stage B SHA: `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` (pin `58236aa3f0f9617b8a7638d08e29a661df0b56cf`; main tip is NOT a new acceptance)
- Accepted payload integrity: **PASS** (package-member blobs matched zip; brakes.js/ipc/bundle/SUMS OK)
- Final installation source package: `DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1.zip` (147639 bytes)
- Package SHA256 verification: **PASS** `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf`
- Backup branch: `backup/ugv-day35-20261204-cursor` (also pre-integration `backup/ugv-day35-pre-main-integration` @ `69e4eec…`)
- Backup commit SHA: `649f46abebff7bb5b3b8c2f37c72212a66fbc50c`
- Remote backup verified: **PASS** — `origin/backup/ugv-day35-20261204-cursor` == `649f46abebff7bb5b3b8c2f37c72212a66fbc50c`
- Feature/fix branches preserved: **YES** (`feature/ugv-day34-autonomous-prep`, `fix/ugv-day35-stage-b-stale-socket`, `feature/ugv-day35-optical-acceptance`)
- Windows private backup: **PASS** `C:\Users\user\Documents\UGV-Day35-secure-20261204\` (INVENTORY.txt updated)
- Saved files: hold-35min recorder/summary/events/journals; optical-standalone pose/plots; absolute accuracy pose; route_visibility.json; scripts
- Unsaved materials: dedicated USB capture dumps not duplicated as separate private files (partial journal + published HOLD reports only); full Pi live configs remain on Pi
- Secrets check: **PASS** (no private keys/passwords/tokens published)
- Final report: `DAY 35/CURSOR-FINAL-REPORT.md`
- DAY36 handover: `DAY 35/CURSOR-DAY36-HANDOVER.md`
- Daily Report: **APPEND PREPARED** (`DAY 35/DAILY-REPORT-FINAL-APPEND.md`) — Google Docs not writable from this session
- Raspberry Pi modified: **NO**
- Pixhawk modified: **NO**
- ExternalNav TX: **OFF**
- Remaining blockers: USB/Pixhawk HOLD FAIL; POWER1 pending; live Stage B install BLOCKED; Pi staged bundle PENDING; physical optical 2 m PENDING
- Ready for operator shutdown: **YES**
- Next step DAY 36: power-on state check → optical 2 m (no traction, separate admission) → POWER1 / USB restabilize → HOLD re-accept → Pi staged bundle / Stage B install (separate admission)

## Control points DAY 35

| Gate | SHA / note |
|---|---|
| Startup State Check PASS | `e9c2b5b9faac9cdd0e52749b6e0b083c6ee63cbb` |
| Readback/Lua restore PASS | `81fb987e229cd5cd8ea7615d5aa3c35d33f6428f` |
| HOLD admission PASS | `dc2d94baf2018181ba9c78273913a789fa012ada` |
| 35-min HOLD FAIL | `0cd2de451076db9370cc4d9a89a7e998f517ecfd` |
| Original Stage B | `58236aa3f0f9617b8a7638d08e29a661df0b56cf` |
| Final accepted Stage B | `98d8643150f17bb1a747a0b94ae258f7cfe5bab9` |
| Optical standalone PASS | `9b633c614c7c410022a2beb78b04ed1d832f4854` |
| Optical absolute accuracy PASS | `55685f6` |
| Optical route visibility PASS | `faf7d4e5574c232c7612d0b5e42b91f695beaa3c` |

## Absolute accuracy (facts)

- Physical: X=+0.030 m, Y=0.000 m, YAW=0°
- Optical mean: X=−0.0356 m, Y=+0.0933 m, YAW=−3.53°
- |ΔX|=0.0656 m PASS; |ΔY|=0.0933 m PASS; |Δψ|=3.53° PASS

## Defects / blockers carried

- 35-min HOLD FAIL — USB/FC disconnect path; POWER1 expected
- Live install BLOCKED until power/USB/HOLD gates clear
- Physical optical 2 m PENDING
- Marker-map tape verification UNKNOWN (pose absolute PASS only)

## Non-actions this closeout

No new development; no safety-interlock / ArUco / ExternalNav / EKF3 / HMI / Lua / VESC / Pi / Pixhawk changes; no ARM/RELEASE/motion; ExternalNav TX left OFF; no optical 2 m; no Stage B install; no service restarts; Pi not powered down by agent.

КІНЕЦЬ ЗВІТУ CURSOR | DAY 35 FINAL
