# DAY 35 — Stage B stale `backend.sock` fix

**Original accepted SHA:** `58236aa3f0f9617b8a7638d08e29a661df0b56cf` (unchanged)  
**Fix branch:** `fix/ugv-day35-stage-b-stale-socket`  
**Prior DAY 35 tip:** `e39eb8fb2ff4f05490b953b456b6c01cb56d5a92`

## Root cause

`OwnerServer` bound `UnixStreamServer` without reclaiming a leftover path. `close()` unlinks the inode on orderly stop, but systemd stop / crash / SIGKILL paths left `/run/ugv-pixhawk-control/backend.sock`. Next start raised `EADDRINUSE`. Stage B pin listed `owner/disarm_control/ipc.py` only as a **dependency** (not installed).

## Fix summary

| Requirement | Implementation |
|---|---|
| Normal stop cleanup | Existing `close()` inode unlink retained |
| Abnormal / SIGKILL recovery | Startup `reclaim_stale_unix_socket()` before bind |
| Stale detection | `connect_ex`; unlink only on `ECONNREFUSED` (same as `clear-backend-sock`) |
| Active socket protection | `err == 0` → `PermissionError` (no unlink) |
| Concurrent Owner | Same active check + parent-dir `flock` during reclaim+bind |
| Race (check vs unlink) | Exclusive `fcntl.flock` on socket parent across reclaim and bind |
| Fail-closed | Non-socket path, access errors, ambiguous errno, missing `fcntl` |
| No unconditional `rm -f` | Reclaim never deletes without refused connect |
| Sole serial ownership | Unchanged; IPC has no serial openers |
| Safety interlocks | No ARM/RELEASE/brake/motion/HMI permission changes |

## Changed files

| Path | Change |
|---|---|
| `DAY 31/patches/stale-socket/ipc.py` | Fixed Owner IPC candidate |
| `DAY 31/patches/stale-socket/ipc.baseline.py` | Baseline `f012923a…` |
| `DAY 31/patches/stale-socket/README.md` | Patch notes |
| `DAY 31/patches/stale-socket/test_reclaim_unix_socket.py` | Linux AF_UNIX lifecycle tests |
| `DAY 31/patches/stale-socket/test_ipc_bundle_target.py` | Manifest/SUMS + install/rollback |
| `DAY 31/integration/bundle.py` | Promote ipc to `TARGETS`; copy fixed candidate in `stage` |
| `DAY 33/FILE-MANIFEST.json` | ipc original + candidate |
| `DAY 33/STAGE-B-SHA256SUMS` | 33 → **35** entries; updated `bundle.py` / `manifest.json` digests |
| `DAY 33/verify_stage_b.py` | Direct source checks for ipc baseline/candidate |
| `DAY 35/STAGE-B-INSTALLATION-RUNBOOK.md` | Candidate install procedure |
| `DAY 35/STAGE-B-SOCKET-FIX-*.md` | This report + test results |

## Digests

| Artifact | SHA256 |
|---|---|
| Baseline ipc | `f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9` |
| Fixed ipc | `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf` |

## Explicit non-changes

Original accepted commit not rewritten. No Pi / Pixhawk / Lua / VESC / ArUco / ExternalNav / EKF3 / HMI permissions / sudoers / STOP-Inhibit weakening. No live install. No 35-min HOLD re-run.
