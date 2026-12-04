# ЗВІТ CURSOR | DAY 35 — READBACK PARAMETERS & LUA

**When:** 2026-12-04T09:39:32Z  
**Baseline:** STARTUP STATE CHECK PASS @ `e9c2b5b9faac9cdd0e52749b6e0b083c6ee63cbb`  
**Accepted Stage B:** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Procedure:** `DAY 34/POST-REPAIR-RUNBOOK.md` §§3/7; Codex `HOLD-STABILITY-PREFLIGHT.md` exclusive readback window; existing `web-direct-lua-install.py` read patterns / MAVFTP read-only intent  

## Operator admission

- Task assignment authorizes **this** Readback/Lua stage (separate from 35-min HOLD).  
- Physical traction isolation + platform fixation: carried from startup admission; software still lists `PHYSICAL_TRACTION_ISOLATION_UNCONFIRMED` (informational).  
- Safe pre-window state confirmed read-only: Owner **959** sole on ACM1, MANUAL/DISARMED, HB fresh, PWM 999/999 HOLD/APPLY, STOP latched, movement=false, TX off, USB over-current none in recent dmesg, FC uptime ~1775 s monotonic with Pi.

## Service window

**BLOCKED — exclusive serial window not opened.**

Approved procedure requires a single Owner stop → exclusive `/dev/ttyACM1` (if02) → `PARAM_REQUEST_READ` (`UGVB_APPLY_ONLY`, `UGVB_SERVICE`, `INITIAL_MODE`) → MAVFTP list/download `/APM/scripts` → close → restore HOLD-only Owner.

| Gate | Result |
|---|---|
| Passwordless `sudo -n /usr/local/libexec/ugv-pixhawk-owners` | **OK** (owners=[959]) |
| Passwordless `sudo -n systemctl stop/start ugv-hmi.service` | **FAIL** — `a password is required` |
| Open second MAVLink on ACM0 while Owner holds ACM1 | **Rejected** (violates sole-access rule) |
| Change params / Lua / write MAVFTP | **Not attempted** |

No Owner stop performed. No second serial client opened. No artifacts left on Pi `/tmp`.

## Parameter / Lua results

| Item | Actual | Expected | Status |
|---|---|---|---|
| `UGVB_APPLY_ONLY` | **not obtained** (Owner API `null`; exclusive readback not run) | `1` | **UNKNOWN** |
| `UGVB_SERVICE` | **not obtained** | `0` | **UNKNOWN** |
| `INITIAL_MODE` (Owner cache) | `0.0` (age ~1415 s at sample) | document only; live boot MANUAL consistent | **cached / stale** — not fresh exclusive readback |
| `MODE_CH` / `FS_ACTION` | `6.0` / `0.0` (Owner cache) | n/a this gate | informational |
| Lua `/APM/scripts/ugv_brake.lua` | **not downloaded** | Stage B pin SHA `e94c97c5b23ecea80e0d2bd1f2b0b9dac3c85836dcd5ab802898408b753058e7` | **UNKNOWN** |
| Lua compliance | not verified | HOLD-only / APPLY-only profile | **UNKNOWN** |
| Parameter compliance | incomplete | APPLY_ONLY=1, SERVICE=0 | **UNKNOWN** |

### Detected discrepancies / blockers

1. **Blocking:** cannot stop/restart `ugv-hmi.service` without interactive sudo password → exclusive service window impossible from this Cursor session.  
2. Owner diagnostic profile does **not** publish `UGVB_APPLY_ONLY` / `UGVB_SERVICE` (only MODE_CH / INITIAL_MODE / FS_ACTION).  
3. `check_hold_only.py` in repo vendors `start_hold_only` import; live Pi uses `/usr/local/libexec/ugv/start_hold_only.py` via drop-in — check **not executed** because APPLY_ONLY readback unavailable and auto HOLD is forbidden.  
4. Flight mode remains **MANUAL** (expected post-boot with `INITIAL_MODE=0`); Stage A `ready=true` historically requires HOLD — deferred to separate HOLD admission.

## Post-attempt state (unchanged; Owner never stopped)

| Check | Value |
|---|---|
| Owner PID before/after | **959 / 959** |
| Sole serial ownership | **yes** — ACM1 → 959 only |
| Heartbeat | **FRESH** (~0.76 s) |
| MANUAL/DISARMED | **yes** (`pixhawk_mode=0`, disarmed) |
| Brake PWM | **999/999** FRESH, APPLY command, `brake_release=HOLD` |
| HOLD-only restored | **N/A** (Owner never left HOLD-only service profile) |
| STOP/Inhibit | **STOP latched**; inhibit present |
| Movement allowed | **false** |
| ExternalNav TX | **OFF**, `sent=0` |
| USB faults | **0** (no new over-current/disconnect during attempt) |
| FC reboot | **0** |

## RESULT: BLOCKED

**Ready for 35-min HOLD: NO**

Requires operator to either:
1. Provide a **passwordless** (or attended) sudo path for one stop/start of `ugv-hmi.service` under the approved exclusive window, **or**  
2. Personally run the exclusive readback/Lua download on Pi and hand Cursor the PARAM_VALUE + Lua SHA256 evidence for documentation-only acceptance.

**GitHub push:** DONE — origin/feature/ugv-day34-autonomous-prep  
**Remote commit SHA:** dc80bed7319214c1af9e80327bc3338341187169

## Constraints honored

- No Pixhawk param writes; no Lua writes; no VESC change; no Stage B install  
- No ARM / RELEASE / motion / ExternalNav TX  
- No dual serial clients; no new committed tools; no 35-min HOLD  
- Abort path: window not opened → Owner left running → safe state preserved  

КІНЕЦЬ ЗВІТУ CURSOR
