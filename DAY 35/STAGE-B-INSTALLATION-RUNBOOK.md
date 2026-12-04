# DAY 35 — Stage B installation runbook (offline prep)

**Accepted Stage B SHA (frozen):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Authority checksums:** `DAY 33/STAGE-B-SHA256SUMS` (33/33) — **not** `DAY 32/STAGE-B-SHA256SUMS`  
**Installer / rollback:** `DAY 31/integration/bundle.py` @ pin (`stage` / `install` / `rollback`)  
**Post-repair context:** `DAY 34/POST-REPAIR-RUNBOOK.md` step 8  
**Socket defect:** see `STAGE-B-SOCKET-DEFECT-REPORT.md` — **not fixed in pin**; operator must clear stale sock around stop/start  

**LIVE INSTALLATION: BLOCKED** until POWER1 / USB over-current hardware acceptance, stable HOLD re-pass, and separate operator admission. This document is offline preparation only. Do not run on Pi from this prep session.

Constraints honored by this procedure: no passwordless `systemctl` (operator types password); no sudoers change; no ARM / RELEASE / ExternalNav TX / motion; no Lua/param rewrite unless separately admitted; VESC traction remains isolated.

---

## 0. Preconditions (all must be true before live install)

| # | Gate | Status at DAY 35 prep |
|---|---|---|
| A | Stage B SOFTWARE READY @ `58236aa` | READY (prior acceptance) |
| B | Readback / Lua HOLD-only | PASS (`b28b9641…`; Stage B Lua `e94c97c5…` **not** auto-flashed by `bundle install`) |
| C | HOLD admission | PASS |
| D | 35-min HOLD stability | **FAIL** (USB over-current / FC reboot) — **blocker** |
| E | Dedicated POWER1 module | **In transit** — **blocker** |
| F | Operator admission for live install | Required at time of install |
| G | HOLD-only recovery already on Pi | Required (`start_hold_only.py` + `zzzz-day30-4e59f5a.conf` match bundle `recovery/`) |

---

## 1. Required files and locations

### 1.1 Source of truth (Windows / archive)

Extract **only** pin `58236aa` (pin is **not** necessarily an ancestor of `feature/ugv-day34-autonomous-prep`):

```text
git fetch origin
git archive --format=tar 58236aa3f0f9617b8a7638d08e29a661df0b56cf \
  "DAY 31" "DAY 32/patches/fc-reboot-safety" "DAY 33/STAGE-B-SHA256SUMS" "DAY 33/FILE-MANIFEST.json" "DAY 33/verify_stage_b.py" \
  > stage-b-58236aa.tar
```

| Path in pin | Role on Pi |
|---|---|
| `DAY 31/integration/bundle.py` | stage / install / rollback |
| `DAY 31/integration/owner-launch.patch`, `hmi-status.patch` | used by `stage` |
| `DAY 31/patches/web-manual-service/payload/**` | candidate sources for `stage` |
| `DAY 31/rc_arbiter.lua`, `DAY 31/hold-only-recovery/**` | staged into bundle |
| `DAY 32/patches/fc-reboot-safety/**` | `fc_boot_guard` + telemetry patch during `stage` |
| `DAY 33/STAGE-B-SHA256SUMS` | authority after `stage` (must match generated `SHA256SUMS`) |
| `DAY 33/FILE-MANIFEST.json` | inventory cross-check |
| `DAY 30/sudo-agent/libexec/clear-backend-sock` | **recommended** safe sock clear (from current tree; not in Stage B replace set) |

### 1.2 Live Pi paths touched by `install` / `rollback`

| Live path | Bundle key |
|---|---|
| `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/pixhawk_telemetry.py` | owner … pixhawk_telemetry.py |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/fc_boot_guard.py` | owner … fc_boot_guard.py |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py` | owner … hold_runner.py |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/owner_bridge.py` | owner … owner_bridge.py |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/control_authority.py` | owner … control_authority.py |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/web_manual_link.py` | owner … web_manual_link.py |
| `/opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py` | frontend … telemetry_bridge.py |
| `/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js` | frontend … brakes.js |
| `/opt/ugv-disarm/package/auth/web_hmi/templates/index.html` | frontend … index.html |

**Not replaced by `bundle apply`:** `disarm_control/ipc.py`, Pixhawk Lua on SD, VESC, sudoers. Lua in staged `candidate/pixhawk/` is package evidence only unless a **separate** MAVFTP admission is given.

### 1.3 Runtime / window paths

| Path | Purpose |
|---|---|
| `/run/ugv-disarm-policy/inhibit` | **Required** for install/rollback (`require_window`) |
| `/run/ugv-pixhawk-control/backend.sock` | Owner Unix socket — clear when stale after stop |
| `/usr/local/libexec/ugv/start_hold_only.py` | HOLD-only recovery (must match bundle `recovery/`) |
| `/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf` | HOLD-only drop-in (must match bundle `recovery/`) |

Units that must be **inactive** during install/rollback: `ugv-hmi.service`, `ugv-command-gateway.service`, `ugv-hmi-auth.service`.

---

## 2. Backup sequence (before any replace)

On Pi, with services still running **or** after stop — copy live files that `install` may replace into a dated directory (operator creates dir; Cursor does not run this now):

```bash
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BK=/var/tmp/ugv-stage-b-backup-$STAMP
mkdir -p "$BK/owner" "$BK/frontend" "$BK/meta"
# Owner TARGETS
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/pixhawk_telemetry.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/fc_boot_guard.py "$BK/owner/" 2>/dev/null || true
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/owner_bridge.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/control_authority.py "$BK/owner/" 2>/dev/null || true
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/web_manual_link.py "$BK/owner/" 2>/dev/null || true
# Frontend TARGETS
cp -a /opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py "$BK/frontend/"
cp -a /opt/ugv-disarm/package/auth/web_hmi/static/brakes.js "$BK/frontend/"
cp -a /opt/ugv-disarm/package/auth/web_hmi/templates/index.html "$BK/frontend/"
# Meta
systemctl show ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service \
  -p Id -p ActiveState -p SubState -p FragmentPath > "$BK/meta/units.txt"
sha256sum "$BK"/owner/* "$BK"/frontend/* > "$BK/meta/SHA256SUMS"
echo "$BK"
```

Keep `$BK` until post-install verification PASS **or** rollback complete. Bundle `original/` is the installer rollback source; `$BK` is the operator safety copy.

---

## 3. Operator administrative commands (SSH, password sudo)

Passwordless sudo covers only limited helpers (e.g. `ugv-pixhawk-owners`), **not** `systemctl`. Operator must enter password for each `sudo` below.

### 3.1 Stop window (exclusive serial / install)

```bash
sudo systemctl stop ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
systemctl is-active ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
# expect: inactive inactive inactive
```

### 3.2 Stale socket clear (mandatory after stop; Stage B does not auto-clear)

Prefer helper if installed as root libexec:

```bash
sudo /usr/local/libexec/ugv/clear-backend-sock
# expect: absent | cleared  — refuse if "socket still active"
```

If helper absent, safe manual clear only when nothing listens:

```bash
# Confirm no Owner process / no listener, then:
sudo rm -f /run/ugv-pixhawk-control/backend.sock
```

Do **not** delete the socket while Owner is active.

### 3.3 Inhibit (required by `bundle.py`)

```bash
sudo mkdir -p /run/ugv-disarm-policy
sudo touch /run/ugv-disarm-policy/inhibit
test -f /run/ugv-disarm-policy/inhibit && echo inhibit_ok
```

### 3.4 Restore Owner after install or abort

```bash
# Clear stale sock again before start
sudo /usr/local/libexec/ugv/clear-backend-sock   # or sudo rm -f … if helper missing
sudo systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
systemctl is-active ugv-hmi.service
# expect: active
# If start fails with Address already in use → re-clear sock → start again
```

### 3.5 Sole serial ownership check (after Owner up)

```bash
# Existing operator helper (passwordless if previously installed):
sudo ugv-pixhawk-owners
# Expect single Owner on ACM; no foreign pymavlink holders
```

---

## 4. Exact install command sequence (when gates clear)

Assume pin tree is at `$PIN` on Pi (extracted from `58236aa`), and Python 3 available.

```bash
# --- A. Preflight (read-only) ---
cd "$PIN"
git rev-parse HEAD 2>/dev/null || echo "use archive pin 58236aa"
test -f "DAY 33/STAGE-B-SHA256SUMS"
test -f "DAY 31/integration/bundle.py"

# --- B. Operator stop + sock + inhibit (section 3) ---

# --- C. Stage on live baseline (must match DEPENDENCIES hashes) ---
BUNDLE=/var/tmp/ugv-stage-b-bundle
rm -rf "$BUNDLE"
sudo python3 "DAY 31/integration/bundle.py" stage "$BUNDLE"
# Compare staged checksums to authority:
( cd "$BUNDLE" && sha256sum -c --strict "$PIN/DAY 33/STAGE-B-SHA256SUMS" )
# Expect 33/33 OK. On mismatch: STOP — do not install; investigate baseline drift.

# --- D. Install (root; units inactive; inhibit present) ---
sudo python3 "DAY 31/integration/bundle.py" install "$BUNDLE"

# --- E. Operator restore Owner (section 3.4–3.5) ---

# --- F. Optional: remove inhibit after Owner healthy ---
sudo rm -f /run/ugv-disarm-policy/inhibit
```

`bundle.py` performs atomic replaces and auto-reverts `changed` files if install raises mid-loop. Still keep `$BK` backup.

**Do not** flash Stage B Lua / change params in this procedure unless a separate admission explicitly adds a MAVFTP window.

---

## 5. Rollback (failed install or failed post-check)

Units must again be inactive; inhibit must exist; recovery files must still match bundle `recovery/`.

```bash
# Operator: stop three units (3.1), clear sock (3.2), ensure inhibit (3.3)
sudo python3 "$PIN/DAY 31/integration/bundle.py" rollback "$BUNDLE"
# Operator: start units (3.4), verify owners (3.5)
```

If `rollback` reports `RECOVERY REQUIRED` / unexpected hash / interrupted state: restore from `$BK` manually with `cp -a` of the nine TARGET files, then start Owner. Do not auto-resume a half-applied tree without hash verification.

Reference: `DAY 33/INSTALL-INTERRUPTION-ACCEPTANCE.md`, `DAY 31/INTEGRATED-INSTALL-ROLLBACK.md`.

---

## 6. Short post-install verification (no motion)

| # | Check | Pass criterion |
|---|---|---|
| 1 | Units | `ugv-hmi` active; auth + gateway as before |
| 2 | Sock | Owner running; `/run/ugv-pixhawk-control/backend.sock` accepts Owner clients; no EADDRINUSE in journal |
| 3 | Serial | Sole Owner on Pixhawk ACM |
| 4 | File hashes | Live digests of TARGETS = `manifest.json` `candidate` hashes |
| 5 | HOLD-only recovery | `start_hold_only.py` + drop-in unchanged vs bundle `recovery/` |
| 6 | APPLY-only | `check_hold_only.py` / readback: `UGVB_APPLY_ONLY=1`, `SERVICE=0` (exclusive window if needed) |
| 7 | Mode | No ARM; no RELEASE; brakes remain APPLY posture for first post-install state |
| 8 | HMI | Tablet shows mode / link / brake command; buttons labeled APPLY / RELEASE (RELEASE not pressed) |

Example hash spot-check after install:

```bash
sha256sum \
  /var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py \
  /opt/ugv-disarm/package/auth/web_hmi/static/brakes.js
# Compare to candidate lines in $BUNDLE/manifest.json / STAGE-B-SHA256SUMS
```

---

## 7. Criteria for physical brake acceptance readiness

Stage B **software install** alone does **not** authorize physical brake acceptance. All of the following:

1. POWER1 (or equivalent dedicated Pixhawk power) installed and USB over-current events absent under load.  
2. Fresh HOLD admission PASS after power fix.  
3. HOLD stability window PASS (re-run recorder under separate admission; prior 35-min FAIL does not count).  
4. Stage B `install` PASS + post-install verification table PASS.  
5. Live APPLY command path observed; PWM/telemetry consistent with APPLY (999/999 class posture per existing acceptance docs).  
6. Traction (VESC C/D) still isolated; no RELEASE / ARM / ExternalNav TX.  
7. Explicit operator admission titled for **physical brake acceptance** (separate from software install admission).

Until then: **SOFTWARE PACKAGE: READY** · **INSTALLATION PROCEDURE: READY** · **LIVE INSTALLATION: BLOCKED**.

---

## 8. Explicit non-goals for this prep

- No live install from Windows prep session.  
- No change to accepted Stage B SHA.  
- No Pi / Pixhawk / Lua / VESC mutation during prep.  
- No 35-min HOLD re-run until hardware repair.  
- No new modules / architecture changes.  
- No sudoers edits.
