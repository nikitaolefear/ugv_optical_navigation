# DAY 35 — Owner stale `backend.sock` reclaim

Promotes `owner/disarm_control/ipc.py` into the Stage B install/rollback target set.

| File | Role |
|---|---|
| `ipc.baseline.py` | Pre-fix Owner IPC (`f012923a…`) — bundle `original/` |
| `ipc.py` | Fixed candidate — safe stale reclaim + flock |

Semantics match `DAY 30/sudo-agent/libexec/clear-backend-sock`: unlink only after `connect_ex` → `ECONNREFUSED`. Active listeners, non-socket paths, access errors, and ambiguous errno are fail-closed. Parent-directory `flock` serializes concurrent Owner starts.
