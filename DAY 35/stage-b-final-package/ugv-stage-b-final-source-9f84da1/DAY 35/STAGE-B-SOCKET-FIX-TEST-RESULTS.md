# DAY 35 — Stage B socket fix — test results

**Branch:** `fix/ugv-day35-stage-b-stale-socket`  
**Commit under test:** `1afe34ae118b027355d00fa1041d34d0f7722c40`

## Targeted checks

| # | Scenario | Result | Evidence |
|---|---|---|---|
| 1 | Clean start (no leftover sock) | **PASS** | Linux `test_05_owner_start_stop_unlinks` |
| 2 | Orderly stop → start | **PASS** | `close()` unlink + Linux start/stop |
| 3 | Abnormal termination recovery | **PASS** | Linux `test_08_sigkill_style_stale_then_restart` |
| 4 | SIGKILL-style leftover | **PASS** | same (path left after `server_close` without unlink) |
| 5 | Stale sock, no listener | **PASS** | Linux `test_02` / `test_06` |
| 6 | Active sock refuse | **PASS** | Linux `test_03` / `test_07` |
| 7 | Concurrent second Owner | **PASS** | Linux `test_09` + parent `flock` |
| 8 | Access / non-socket fail-closed | **PASS** | Linux `test_04` |
| 9 | Safety interlocks unchanged | **PASS** | Diff limited to ipc lifecycle |
| 10 | Installer/rollback for ipc | **PASS** | `test_ipc_bundle_target` 5/5 (Windows + Linux) |

## Regression (affected components only)

| Suite | Host | Result |
|---|---|---|
| `test_ipc_bundle_target` | Windows offline | **PASS** 5/5 |
| `test_ipc_bundle_target` | Linux cloud @ `1afe34a` | **PASS** 5/5 |
| `test_reclaim_unix_socket` | Windows offline | **BLOCKED** (no AF_UNIX/fcntl) — not counted as PASS |
| `test_reclaim_unix_socket` | Linux cloud @ `1afe34a` | **PASS** 9/9 |
| Full Stage B E2E / HMI/Lua | — | **Not re-run** (unchanged scope) |
| Full `bundle.stage` on Pi baseline | — | **Not run** (no Pi; LIVE INSTALL BLOCKED) |

## Linux runtime verification

**PASS** on Linux cloud agent ([socket lifecycle run](bc-aadcb043-c831-49c0-abae-1dec02269197)) at HEAD `1afe34a`.

```text
python3 -m unittest 'DAY 31.patches.stale-socket.test_ipc_bundle_target' -v
→ Ran 5 tests OK

python3 "DAY 31/patches/stale-socket/test_reclaim_unix_socket.py" -v
→ Ran 9 tests OK (AF_UNIX + fcntl)
```

## Manifest / SHA256

| Item | Status |
|---|---|
| `FILE-MANIFEST.json` includes ipc | **PASS** |
| `STAGE-B-SHA256SUMS` 35 entries | **PASS** |
| Fixed candidate `c119bccd…` | **PASS** |
| Baseline `f012923a…` | **PASS** |
