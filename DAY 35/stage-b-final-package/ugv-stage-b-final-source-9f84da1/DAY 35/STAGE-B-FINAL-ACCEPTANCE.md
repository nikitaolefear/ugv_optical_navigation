# DAY 35 — Stage B final acceptance (socket-fix candidate)

**Original accepted Stage B SHA (frozen):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Final candidate tip:** `9f84da15a53db004148df1110a4a2f2b4f1400e6`  
**Socket-fix implementation commit:** `1afe34ae118b027355d00fa1041d34d0f7722c40`  
**Branch:** `fix/ugv-day35-stage-b-stale-socket`

## Diff vs original accepted pin

Only socket-fix + packaging/docs (13 paths). Unchanged: web-manual payload, hold-only recovery content, fc-reboot-safety, Lua/Pixhawk sources, HMI brake logic, VESC limits, ArUco/ExternalNav/EKF3.

| Path | Role |
|---|---|
| `DAY 31/patches/stale-socket/ipc.py` | Fixed Owner IPC |
| `DAY 31/patches/stale-socket/ipc.baseline.py` | Baseline `f012923a…` |
| `DAY 31/patches/stale-socket/test_*.py` | Targeted tests |
| `DAY 31/integration/bundle.py` | ipc promoted to `TARGETS` |
| `DAY 33/FILE-MANIFEST.json` / `STAGE-B-SHA256SUMS` | 35-entry candidate inventory |
| `DAY 33/verify_stage_b.py` | Direct ipc source checks |
| `DAY 35/*` | Defect/fix/runbook/acceptance docs |

## Acceptance criteria

| Criterion | Verdict | Evidence |
|---|---|---|
| Stale `backend.sock` defect fixed | **PASS** | `reclaim_stale_unix_socket` + `OwnerServer.start` flock; FIX-REPORT |
| Linux tests 14/14 match candidate | **PASS** | 5/5 bundle + 9/9 reclaim @ `1afe34a`; stamped in FIX-TEST-RESULTS; tip `9f84da1` only updates that stamp |
| Active socket not deleted | **PASS** | `connect_ex==0` → PermissionError |
| Concurrent Owner blocked | **PASS** | Linux `test_09` + flock |
| Sole serial ownership | **PASS** | IPC has no serial openers; Owner ACM policy unchanged |
| Fail-closed | **PASS** | non-socket / access / ambiguous errno / no fcntl |
| STOP/Inhibit not weakened | **PASS** | `require_window` + recovery drop-in unchanged |
| No automatic ARM/RELEASE | **PASS** | No arm/release/brake/motion edits in diff |
| Unchanged components = original Stage B | **PASS** | No diff under web-manual-service payload / hold-only-recovery / fc-reboot-safety |
| Installer/rollback covers changed files | **PASS** | ipc in `TARGETS`; unit install/rollback PASS |

**SOFTWARE ACCEPTANCE: PASS** for the socket-fix candidate relative to pin `58236aa`.

## Package readiness (split)

| Artifact | Status |
|---|---|
| Final **source** installation package | **READY** — `DAY 35/stage-b-final-package/` (zip + tree + SHA256SUMS) |
| Staged install bundle (`bundle.py stage` output matching SUMS) | **BLOCKED** until run on Pi live baseline (Windows has no `/var/lib/ugv-day30-4e59f5a` tree) |
| **FINAL INSTALLATION PACKAGE** label | **READY** for source transfer; staged-on-Pi step remains operator prerequisite |
| LIVE INSTALLATION | **BLOCKED** — USB/Pixhawk power instability; POWER1; HOLD stability re-pass; operator admission |

## Non-goals completed

No code changes in this acceptance pass. No Pi/Pixhawk/Lua/VESC mutation. No re-run of 14/14 without cause. Original pin commit not rewritten.
