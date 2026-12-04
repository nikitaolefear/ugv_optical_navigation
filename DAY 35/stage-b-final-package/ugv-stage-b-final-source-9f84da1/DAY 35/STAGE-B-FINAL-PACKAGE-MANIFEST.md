# DAY 35 — Stage B final package manifest

## Package location (Windows)

| Item | Value |
|---|---|
| Directory | `DAY 35/stage-b-final-package/` |
| Source tree | `ugv-stage-b-final-source-9f84da1/` |
| Transfer archive | `ugv-stage-b-final-source-9f84da1.zip` |
| Archive size / SHA256 | Generated at pack time into `SHA256SUMS` and `PACKAGE-README.txt` — those files are authoritative |
| Outer sums | `DAY 35/stage-b-final-package/SHA256SUMS` |
| Inner file sums | `ugv-stage-b-final-source-9f84da1/SHA256SUMS` |
| Identity | `PACKAGE-IDENTITY.json` |

**Kind:** `stage_b_final_source` — complete source for `bundle.py stage/install/rollback` on Pi.  
**Not included:** pre-built staged bundle (`original/` + `candidate/` tree). That requires `python3 bundle.py stage` against live Pi baseline hashes.

## Git identity

| Field | SHA |
|---|---|
| Original accepted Stage B | `58236aa3f0f9617b8a7638d08e29a661df0b56cf` |
| Final candidate tip | `9f84da15a53db004148df1110a4a2f2b4f1400e6` |
| Socket fix commit | `1afe34ae118b027355d00fa1041d34d0f7722c40` |

## Install TARGET paths (live)

| Bundle key | Live path |
|---|---|
| `owner/owner/web_hmi/pixhawk_telemetry.py` | `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/pixhawk_telemetry.py` |
| `owner/owner/web_hmi/fc_boot_guard.py` | `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/fc_boot_guard.py` |
| `owner/owner/stop_latch_test/hold_runner.py` | `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py` |
| `owner/production_stop/owner_bridge.py` | `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/owner_bridge.py` |
| `owner/production_stop/control_authority.py` | `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/control_authority.py` |
| `owner/production_stop/web_manual_link.py` | `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/web_manual_link.py` |
| `owner/disarm_control/ipc.py` | `/var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py` |
| `frontend/auth/web_hmi/telemetry_bridge.py` | `/opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py` |
| `frontend/auth/web_hmi/static/brakes.js` | `/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js` |
| `frontend/auth/web_hmi/templates/index.html` | `/opt/ugv-disarm/package/auth/web_hmi/templates/index.html` |

Authority: `DAY 33/FILE-MANIFEST.json` + `DAY 33/STAGE-B-SHA256SUMS` (35 staged-bundle entries after `stage`).

## Dependencies (must match baseline; not replaced except via TARGETS)

| Key | Expected SHA256 prefix |
|---|---|
| `frontend/auth/web_hmi/app.py` | `7eb621d2…` |
| `frontend/disarm_control/gateway.py` | `acda6244…` |
| `frontend/disarm_control/ipc.py` | `3512fd0a…` |
| `owner/production_stop/brake_link.py` | `19dc0a53…` |
| `owner/production_stop/bench_brake_link.py` | `1b84d71e…` |

## Recovery / systemd (required present; not rewritten by apply)

| File | Live path |
|---|---|
| `start_hold_only.py` | `/usr/local/libexec/ugv/start_hold_only.py` |
| `zzzz-day30-4e59f5a.conf` | `/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf` |

Units inactive during install/rollback: `ugv-hmi.service`, `ugv-command-gateway.service`, `ugv-hmi-auth.service`.  
Inhibit required: `/run/ugv-disarm-policy/inhibit`.

## Source package contents (included)

- Installer/rollback: `DAY 31/integration/bundle.py` (+ patches used by `stage`)
- Socket fix payload: `DAY 31/patches/stale-socket/`
- Web-manual / brake Stage B sources: `DAY 31/patches/web-manual-service/`
- HOLD-only recovery: `DAY 31/hold-only-recovery/`
- FC reboot safety: `DAY 32/patches/fc-reboot-safety/`
- Reference Lua: `DAY 30/pixhawk/ugv_brake.lua`, `DAY 31/rc_arbiter.lua`
- Optional operator helper: `DAY 30/sudo-agent/libexec/clear-backend-sock`
- Pin inventory: `DAY 33/STAGE-B-SHA256SUMS`, `FILE-MANIFEST.json`, `verify_stage_b.py`
- Prior DAY 35 socket reports/runbook

## Completeness

| Check | Status |
|---|---|
| All install sources in archive (no local-only paths) | **YES** |
| Fixed ipc + baseline in package | **YES** |
| Installer/rollback present | **YES** |
| Manifest + Stage B SUMS present | **YES** |
| Pre-staged `original/`+`candidate/` bundle | **NO** — build on Pi via `bundle.py stage` |
| Secrets | **NONE** scanned |

## Readiness labels

- **FINAL SOURCE PACKAGE: READY**
- **STAGED INSTALLATION BUNDLE: BLOCKED** (needs Pi baseline)
- **LIVE INSTALLATION: BLOCKED** (hardware / HOLD)
