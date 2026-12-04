# DAY 35 — Stage B vs stale `backend.sock` defect

**Accepted Stage B SHA:** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Live symptom (DAY 35 twice):** after `systemctl stop ugv-hmi.service`, pathname `/run/ugv-pixhawk-control/backend.sock` remains; next `start` fails with `OSError: [Errno 98] Address already in use` in `disarm_control/ipc.py` (`UnixStreamServer` bind). Operator recovery: confirm no listener → `rm -f` sock → `start`.

## Verdict: **NO** (not covered by accepted Stage B package)

| Question | Answer |
|---|---|
| Stale socket defect covered in Stage B? | **NO** |
| Normal stop handling (unlink sock)? | **NO** in Stage B payload / recovery unit |
| Abnormal termination handling? | **NO** automatic cleanup in Stage B |
| Startup socket recovery (unlink-before-bind if stale)? | **NO** in Stage B; baseline `ipc.py` bind fails on leftover path |
| Active socket protection? | **Not in Stage B.** External helper `DAY 30/sudo-agent/libexec/clear-backend-sock` refuses unlink unless `connect_ex` → `ECONNREFUSED` |
| Sole serial ownership preserved by Stage B sock logic? | N/A — Stage B does not touch sock lifecycle; serial ownership remains Owner ACM1 policy |

## Evidence in accepted package

1. **`DAY 33/STAGE-B-SHA256SUMS` @ `58236aa`** lists Owner overlays (`hold_runner.py`, bridges, HMI, Lua, recovery) — **no** `disarm_control/ipc.py` candidate replace.  
2. **`DAY 31/integration/bundle.py` @ pin** lists `owner/disarm_control/ipc.py` only under **`DEPENDENCIES`** (baseline hash must match; file is **not** installed/replaced by `apply`).  
3. **`bundle.py` `apply`/`require_window`:** requires `ugv-hmi` / gateway / auth **inactive**; performs atomic file replaces; **does not** clear `backend.sock`.  
4. **Recovery drop-in** `recovery/zzzz-day30-4e59f5a.conf`: only `ExecStart` via `start_hold_only.py` — **no** `ExecStopPost` / sock clear.  
5. Historical note already in tree: `DAY 30/install-web-ready-fix.sh` lines 67–71 — *“OwnerServer does not unlink-on-start; a leftover backend.sock after stop causes EADDRINUSE”* — installers manually `rm -f` sock; **not** promoted into Stage B Owner code.

## Existing tests evidence

| Artifact | Relevance |
|---|---|
| Stage B offline install/rollback / interruption tests | Cover file replace / SHA / inactive units — **not** Unix sock EADDRINUSE |
| `DAY 30/sudo-agent/libexec/clear-backend-sock` | Safe stale clear helper (active connect refused) — **outside** Stage B pin; **not** wired on live Pi as stop/start automation |
| Live DAY 35 journal | Confirms defect still present on current Owner |

## Minimal fix plan (do **not** implement without separate approval)

**Preferred (Owner-side, sole owner preserved):** in baseline `owner/disarm_control/ipc.py` `start()` (or equivalent OwnerServer): before `UnixStreamServer` bind, if path exists as socket and `connect_ex` returns `ECONNREFUSED`, `unlink` then bind; if connect succeeds, abort (do not steal live Owner). Add unit test for stale-vs-active. Optionally include fixed `ipc.py` in a **future** Stage B revision (would change accepted SHA — out of scope now).

**Alternative (systemd):** `ExecStopPost=` root helper identical to `clear-backend-sock` semantics; still refuse if listener present.

**Operational (current runbook):** after every Owner stop, before start:  
`fuser`/owners check → if sock exists and no process → `rm -f /run/ugv-pixhawk-control/backend.sock` → `systemctl start ugv-hmi.service`.

## Code changes in this prep

**None.** Accepted Stage B SHA unchanged.
