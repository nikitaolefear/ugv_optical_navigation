# DAY 35 — Stage B final installation runbook (operator)

**Candidate:** `fix/ugv-day35-stage-b-stale-socket` @ `9f84da1`  
**Source package:** `DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1.zip`  
**Zip SHA256:** see `DAY 35/stage-b-final-package/SHA256SUMS` (authoritative)  
**LIVE INSTALLATION: BLOCKED** until USB/Pixhawk power acceptance, POWER1, stable HOLD re-pass, and explicit operator admission. Commands below are prepared only — **do not run on the rover in this session**.

Operator types password for `sudo` (`systemctl` is not passwordless).

---

## 1. Admission gate (before any Pi change)

All must be true:

1. Software acceptance PASS (`STAGE-B-FINAL-ACCEPTANCE.md`).
2. Hardware: USB over-current resolved; POWER1 (or equivalent) accepted.
3. Fresh HOLD admission + stability window PASS (prior 35-min FAIL does not count).
4. Written operator admission for **Stage B live install**.
5. Traction isolated; no ARM / RELEASE / ExternalNav TX / motion planned in this window.

If any fail → **STOP**. Do not transfer or install.

---

## 2. Verify package SHA256 (Windows)

```powershell
cd C:\Users\user\UGV-Day30\wt\DAY 35\stage-b-final-package
Get-Content SHA256SUMS
Get-FileHash .\ugv-stage-b-final-source-9f84da1.zip -Algorithm SHA256
# Hash must match SHA256SUMS
```

```bash
cd "DAY 35/stage-b-final-package"
sha256sum -c SHA256SUMS
```

---

## 3. Backup live configuration (on Pi, when admitted)

```bash
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BK=/var/tmp/ugv-stage-b-backup-$STAMP
mkdir -p "$BK/owner" "$BK/frontend" "$BK/meta"
cp -a /var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/pixhawk_telemetry.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/fc_boot_guard.py "$BK/owner/" 2>/dev/null || true
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/owner_bridge.py "$BK/owner/"
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/control_authority.py "$BK/owner/" 2>/dev/null || true
cp -a /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/web_manual_link.py "$BK/owner/" 2>/dev/null || true
cp -a /opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py "$BK/frontend/"
cp -a /opt/ugv-disarm/package/auth/web_hmi/static/brakes.js "$BK/frontend/"
cp -a /opt/ugv-disarm/package/auth/web_hmi/templates/index.html "$BK/frontend/"
systemctl show ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service \
  -p Id -p ActiveState -p SubState > "$BK/meta/units.txt"
sha256sum "$BK"/owner/* "$BK"/frontend/* > "$BK/meta/SHA256SUMS"
echo "$BK"
```

---

## 4. Transfer package to Raspberry Pi

From Windows (example; adjust user/host):

```powershell
scp "DAY 35\stage-b-final-package\ugv-stage-b-final-source-9f84da1.zip" ugvs2@<PI_HOST>:/var/tmp/
```

On Pi:

```bash
cd /var/tmp
# Copy SHA256SUMS from the package directory together with the zip, then:
sha256sum -c SHA256SUMS
unzip -q ugv-stage-b-final-source-9f84da1.zip
PIN=/var/tmp/ugv-stage-b-final-source-9f84da1
cd "$PIN"
sha256sum -c SHA256SUMS
test -f "DAY 31/integration/bundle.py"
test -f "DAY 31/patches/stale-socket/ipc.py"
test -f "DAY 33/STAGE-B-SHA256SUMS"
```

---

## 5. Stop services (exclusive window)

```bash
sudo systemctl stop ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
systemctl is-active ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
# expect: inactive inactive inactive

sudo mkdir -p /run/ugv-disarm-policy
sudo touch /run/ugv-disarm-policy/inhibit
```

Optional safe sock clear (not required after ipc fix, still valid):

```bash
sudo /usr/local/libexec/ugv/clear-backend-sock || true
# or use helper copied from package: sudo bash "$PIN/DAY 30/sudo-agent/libexec/clear-backend-sock"
```

---

## 6. Stage + install Stage B

```bash
PIN=/var/tmp/ugv-stage-b-final-source-9f84da1
BUNDLE=/var/tmp/ugv-stage-b-bundle
rm -rf "$BUNDLE"
sudo python3 "$PIN/DAY 31/integration/bundle.py" stage "$BUNDLE"
( cd "$BUNDLE" && sha256sum -c --strict "$PIN/DAY 33/STAGE-B-SHA256SUMS" )
# expect 35/35 OK — if mismatch: STOP, do not install

sudo python3 "$PIN/DAY 31/integration/bundle.py" install "$BUNDLE"
```

Confirm ipc candidate on disk:

```bash
sha256sum /var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py
# expect: c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf
```

---

## 7. Start services

```bash
sudo systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
systemctl is-active ugv-hmi.service
# expect: active
journalctl -u ugv-hmi.service -n 40 --no-pager | grep -E 'Address already in use|backend.sock|Error' || true
sudo rm -f /run/ugv-disarm-policy/inhibit
```

---

## 8. Post-install verification (no motion)

```bash
# Owner + socket
systemctl is-active ugv-hmi.service
test -S /run/ugv-pixhawk-control/backend.sock && echo sock_present
sudo ugv-pixhawk-owners
# expect sole Owner on ACM

# stop → start sock reclaim smoke (optional, admitted only)
# sudo systemctl stop ugv-hmi.service
# sudo systemctl start ugv-hmi.service
# expect active without manual rm

# Safety posture
# APPLY-only / SERVICE=0 via existing check_hold_only window if needed
# Do NOT ARM, RELEASE, ExternalNav TX, or move
```

HMI: mode/link/brake labels visible; RELEASE not pressed. STOP/Inhibit behavior unchanged.

---

## 9. Rollback (if install or post-check fails)

```bash
sudo systemctl stop ugv-hmi.service ugv-command-gateway.service ugv-hmi-auth.service
sudo touch /run/ugv-disarm-policy/inhibit
sudo python3 "$PIN/DAY 31/integration/bundle.py" rollback "$BUNDLE"
# or restore from $BK if rollback blocked
sudo systemctl start ugv-hmi-auth.service ugv-command-gateway.service ugv-hmi.service
sha256sum /var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py
# after full rollback of ipc: f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9
sudo rm -f /run/ugv-disarm-policy/inhibit
```

---

## 10. Prep for physical brake acceptance (after successful install)

Not part of software install. Separately require:

1. Install PASS + section 8 PASS.  
2. Stable HOLD after power fix.  
3. Explicit admission titled **physical brake acceptance**.  
4. Traction still isolated; VESC ±2% unchanged; no RELEASE until that admission.

Until hardware gates clear: keep **LIVE INSTALLATION BLOCKED**.
