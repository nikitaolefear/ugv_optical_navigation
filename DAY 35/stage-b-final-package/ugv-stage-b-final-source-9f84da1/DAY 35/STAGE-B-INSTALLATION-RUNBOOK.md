# DAY 35 — Stage B installation runbook (socket-fix candidate)

**Original accepted Stage B SHA (frozen, unchanged):** `58236aa3f0f9617b8a7638d08e29a661df0b56cf`  
**Socket-fix candidate branch:** `fix/ugv-day35-stage-b-stale-socket`  
**Authority checksums (candidate):** `DAY 33/STAGE-B-SHA256SUMS` (**35/35**) — **not** `DAY 32/…` and **not** the 33-entry pin from `58236aa` alone  
**Installer / rollback:** `DAY 31/integration/bundle.py` on this branch (`stage` / `install` / `rollback`)  
**Socket fix:** `DAY 31/patches/stale-socket/ipc.py` → install target `owner/disarm_control/ipc.py`  
**Defect / fix reports:** `STAGE-B-SOCKET-DEFECT-REPORT.md`, `STAGE-B-SOCKET-FIX-REPORT.md`

**LIVE INSTALLATION: BLOCKED** until POWER1 / USB over-current hardware acceptance, stable HOLD re-pass, targeted acceptance of this candidate, and separate operator admission. Do not install on the rover from this session.

Constraints: no passwordless `systemctl`; no sudoers change; no ARM / RELEASE / ExternalNav TX / motion; no Lua/param rewrite unless separately admitted; VESC traction isolated.

---

## 0. Preconditions

| # | Gate | Notes |
|---|---|---|
| A | Candidate software + SUMS 35/35 | This branch; original pin `58236aa` remains reference baseline |
| B | Readback / Lua HOLD-only | PASS on live (`b28b9641…`); Stage B Lua **not** auto-flashed by `bundle install` |
| C | HOLD admission | PASS (prior) |
| D | 35-min HOLD stability | **FAIL** — **blocker** |
| E | POWER1 | **In transit** — **blocker** |
| F | Targeted acceptance of socket fix | Required before live install |
| G | HOLD-only recovery on Pi | `start_hold_only.py` + drop-in match bundle `recovery/` |

---

## 1. Required files

### 1.1 Source tree (candidate branch)

```text
git fetch origin
git archive --format=tar origin/fix/ugv-day35-stage-b-stale-socket \
  "DAY 31" "DAY 32/patches/fc-reboot-safety" \
  "DAY 33/STAGE-B-SHA256SUMS" "DAY 33/FILE-MANIFEST.json" "DAY 33/verify_stage_b.py" \
  > stage-b-socket-fix.tar
```

| Path | Role |
|---|---|
| `DAY 31/integration/bundle.py` | stage / install / rollback (**includes ipc target**) |
| `DAY 31/patches/stale-socket/ipc.py` | fixed Owner IPC candidate |
| `DAY 31/patches/stale-socket/ipc.baseline.py` | original IPC (`f012923a…`) |
| `DAY 33/STAGE-B-SHA256SUMS` | 35-entry authority after `stage` |
| `DAY 33/FILE-MANIFEST.json` | install/rollback manifest |

### 1.2 Live paths touched (adds ipc)

Same nine prior TARGETS **plus**:

| Live path | Bundle key |
|---|---|
| `/var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py` | `owner/disarm_control/ipc.py` |

Runtime: `/run/ugv-pixhawk-control/backend.sock` — Owner now reclaims stale path on start (no unconditional `rm -f`). Manual `clear-backend-sock` remains valid as operator fallback.

---

## 2. Backup (before replace)

Include ipc in the dated backup:

```bash
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BK=/var/tmp/ugv-stage-b-backup-$STAMP
mkdir -p "$BK/owner" "$BK/frontend" "$BK/meta"
cp -a /var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py "$BK/owner/"
# …also copy the other TARGET files as in prior runbook…
sha256sum "$BK"/owner/* "$BK"/frontend/* > "$BK/meta/SHA256SUMS"
echo "$BK"
```

---

## 3. Operator admin commands (password sudo)

```bash
sudo systemctl stop ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
systemctl is-active ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
# expect inactive

sudo mkdir -p /run/ugv-disarm-policy
sudo touch /run/ugv-disarm-policy/inhibit

# Optional pre-start clear (safe helper); Owner start also reclaim stale:
# sudo /usr/local/libexec/ugv/clear-backend-sock

# After install:
sudo systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
systemctl is-active ugv-hmi.service
sudo ugv-pixhawk-owners   # sole Owner on ACM
```

Do **not** use automatic unconditional `rm -f` as the primary recovery path after this candidate is installed.

---

## 4. Install sequence (when gates clear)

```bash
cd "$PIN"   # tree from fix/ugv-day35-stage-b-stale-socket
BUNDLE=/var/tmp/ugv-stage-b-bundle
rm -rf "$BUNDLE"
sudo python3 "DAY 31/integration/bundle.py" stage "$BUNDLE"
( cd "$BUNDLE" && sha256sum -c --strict "$PIN/DAY 33/STAGE-B-SHA256SUMS" )  # 35/35
sudo python3 "DAY 31/integration/bundle.py" install "$BUNDLE"
# restore Owner (section 3); then:
sudo rm -f /run/ugv-disarm-policy/inhibit
```

---

## 5. Rollback

```bash
# stop units + inhibit (section 3)
sudo python3 "$PIN/DAY 31/integration/bundle.py" rollback "$BUNDLE"
# start units; confirm ipc digest == baseline f012923a… if rolling back socket fix
```

---

## 6. Post-install checks (no motion)

| # | Check | Pass |
|---|---|---|
| 1 | Units active | `ugv-hmi` active |
| 2 | ipc digest | live = candidate `c119bccd…` |
| 3 | stop → start | no EADDRINUSE; sock present only while Owner runs |
| 4 | Serial | sole Owner |
| 5 | APPLY-only | unchanged; no ARM/RELEASE |
| 6 | HMI | APPLY/RELEASE labels; RELEASE not pressed |

---

## 7. Brake acceptance readiness

Unchanged: POWER1 + stable HOLD PASS + candidate acceptance + explicit physical-brake admission. Traction remains isolated.

**SOFTWARE PACKAGE (original pin):** READY @ `58236aa`  
**SOCKET-FIX CANDIDATE:** ready for **targeted** acceptance after Linux runtime evidence  
**INSTALLATION PROCEDURE:** READY (this runbook)  
**LIVE INSTALLATION:** BLOCKED
