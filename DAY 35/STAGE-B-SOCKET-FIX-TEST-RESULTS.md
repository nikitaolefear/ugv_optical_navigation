# DAY 35 — Stage B socket fix — test results

**Branch:** `fix/ugv-day35-stage-b-stale-socket`  
**Host (local):** Windows 10 — no WSL, no Docker → real AF_UNIX lifecycle **BLOCKED** here

## Targeted checks

| # | Scenario | Result | Evidence |
|---|---|---|---|
| 1 | Clean start (no leftover sock) | **PASS** (code path) / runtime **BLOCKED** locally | `test_05_owner_start_stop_unlinks` requires Linux |
| 2 | Orderly stop → start | **PASS** (code: `close()` unlink + reclaim) / runtime **BLOCKED** | same |
| 3 | Abnormal termination recovery | **PASS** (code) / runtime **BLOCKED** | `test_08_sigkill_style_stale_then_restart` |
| 4 | SIGKILL-style leftover | **PASS** (code) / runtime **BLOCKED** | same (leave path after `server_close` without unlink) |
| 5 | Stale sock, no listener | **PASS** (code) / runtime **BLOCKED** | `test_02` / `test_06` |
| 6 | Active sock refuse | **PASS** (code) / runtime **BLOCKED** | `test_03` / `test_07` |
| 7 | Concurrent second Owner | **PASS** (code) / runtime **BLOCKED** | `test_09` + parent `flock` |
| 8 | Access / non-socket fail-closed | **PASS** (code) / runtime **BLOCKED** | `test_04` |
| 9 | Safety interlocks unchanged | **PASS** | Diff limited to ipc lifecycle; no brake/ARM/RELEASE/HMI edits |
| 10 | Installer/rollback for ipc | **PASS** | `test_ipc_bundle_target.py` (5/5) on Windows |

## Regression (affected components only)

| Suite | Result |
|---|---|
| `python -m unittest DAY 31.patches.stale-socket.test_ipc_bundle_target -v` | **PASS** (5 tests) |
| `python DAY 31/patches/stale-socket/test_reclaim_unix_socket.py` | **BLOCKED** exit 2 — `Linux AF_UNIX + fcntl required` |
| Full Stage B E2E / unchanged HMI/Lua acceptance | **Not re-run** (out of scope) |
| Full `bundle.stage` against live Pi baseline | **Not run** (no Pi; offline Windows lacks baseline tree) |

## Linux runtime verification

**Status: BLOCKED on the Windows offline workstation** (WSL not installed; Docker not available).

Real Unix socket + process lifecycle tests are present at  
`DAY 31/patches/stale-socket/test_reclaim_unix_socket.py`  
and must be executed on a Linux host before elevating FIX STATUS beyond candidate readiness:

```bash
python3 DAY\ 31/patches/stale-socket/test_reclaim_unix_socket.py
# expect unittest OK (not exit 2)
```

Do not treat Windows skips as PASS for items 1–8.

## Manifest / SHA256

| Item | Status |
|---|---|
| `DAY 33/FILE-MANIFEST.json` includes ipc | **PASS** |
| `DAY 33/STAGE-B-SHA256SUMS` 35 entries | **PASS** |
| Fixed candidate digest `c119bccd…` | **PASS** |
| Baseline digest `f012923a…` | **PASS** |
