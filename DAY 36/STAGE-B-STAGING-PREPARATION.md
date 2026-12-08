# DAY 36 — Stage B staging preparation

**Date:** 2026-12-07  
**Base main:** `da29dd7d69333b7055c2aa26d1040a291973d80e`  
**Accepted Stage B:** `98d8643150f17bb1a747a0b94ae258f7cfe5bab9`  
**Installer:** `DAY 31/integration/bundle.py` inside `DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1`  
**Authority after `stage`:** `DAY 33/STAGE-B-SHA256SUMS` (35 lines)  
**Staged bundle:** **NOT READY**  
**LIVE INSTALLATION:** **BLOCKED**

This preparation does not copy files to the Pi, does not run `stage`, and does not change the accepted payload.

## Source package

| Item | Value |
|---|---|
| Zip | `DAY 35/stage-b-final-package/ugv-stage-b-final-source-9f84da1.zip` |
| Size | 147639 bytes |
| SHA256 | `cfa7b0c66730c1fbbea82bf9af1a8268a2ca721e209df56ddfa7243ed876afaf` |
| Check on this Windows tree | **MATCH** `DAY 35/stage-b-final-package/SHA256SUMS` |
| Staged bundle inside the zip | **absent** (`PACKAGE-README.txt`) |

Windows check already performed offline:

```powershell
Get-FileHash .\ugv-stage-b-final-source-9f84da1.zip -Algorithm SHA256
Get-Content .\SHA256SUMS
```

## Why the bundle is not formed here

`bundle.py stage` copies the **live** Pi files into `original/`, checks them against the pinned baseline, then builds `candidate/` from the accepted patches. The Pi paths are `/var/lib/ugv-day30-4e59f5a/payload` and `/opt/ugv-disarm/package`. On mismatch it raises `Baseline mismatch` and writes nothing usable.

Windows private trees (`UGV-Day31` through `UGV-Day36` under Documents) do not contain those live baseline files. `ipc.baseline.py` in the source package is the pinned IPC blob only. It is not a snapshot of the current Pi. The Pi was not read in this offline task. A bundle built from anything else would not be the current Pi baseline, so it is not marked READY.

Expected result of a future `stage`, if the live files still match, is the 35-file tree already listed in `DAY 33/STAGE-B-SHA256SUMS` and `DAY 33/FILE-MANIFEST.json`. Original and candidate hashes for the ten install targets are in that manifest. Three original targets are pinned as absent: `fc_boot_guard.py`, `control_authority.py`, `web_manual_link.py`.

## Pi baseline `stage` requires

Present and equal to the pin in `bundle.py`:

| Live path | SHA256 |
|---|---|
| `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/pixhawk_telemetry.py` | `59c34de14bf7fcc705ee1f2e5ad37734faefe56610bf8bfb503533e380d6b6a9` |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py` | `554a77f44eb28eea20862460b8e9354bdc33c55573f6de9117f59b35f3f1f3b3` |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/owner_bridge.py` | `f62201088ef44847fe7afc78e53ef563538bc7993b24711f191192247504aef8` |
| `/var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py` | `f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9` |
| `/opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py` | `28f60e8a1b1aef48a36451b048f0e5c0b73d5f00a391afd1b14e447862d8d785` |
| `/opt/ugv-disarm/package/auth/web_hmi/static/brakes.js` | `656aa2cbc5e84bb9cabb2a13031625c30757fa81b0455248be70cecacbb0da83` |
| `/opt/ugv-disarm/package/auth/web_hmi/templates/index.html` | `d024e30a6d986e41dc0184e1be9f526a9e5f85383654e39905f3fb202c53c4d3` |
| `/opt/ugv-disarm/package/auth/web_hmi/app.py` | `7eb621d2ab7d73fac807453de81097e0496c0dcfd4e8d86784a4d7d4e3e0bf2b` |
| `/opt/ugv-disarm/package/disarm_control/gateway.py` | `acda624468bc5f3f72362f2e7fa3f818a849e5097a66940842cb080310de13fc` |
| `/opt/ugv-disarm/package/disarm_control/ipc.py` | `3512fd0a81a2952396f60433737c4cdc3eb4d74a9ffa9f039d58106bcfad3e25` |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/brake_link.py` | `19dc0a538a50dccbf2c6b00dfc36f967fcb983efa0e41d0ae51c42636af2a1ae` |
| `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/bench_brake_link.py` | `1b84d71e4766c57aa8ca95534930199001e7db1674ff0ab5f199ebe8047600af` |

Absent before `stage`:

- `/var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/fc_boot_guard.py`
- `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/control_authority.py`
- `/var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/web_manual_link.py`

`install` also requires the HOLD-only recovery already on the Pi to match the package copies:

| Live path | SHA256 |
|---|---|
| `/usr/local/libexec/ugv/start_hold_only.py` | `6c4c0ac8367472b863eb93cd59faf755b1d4a8e6b726b650e0cc3f10475672c7` |
| `/etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf` | `64aa4a5f9ea5100313f4663b2b201725541000a080767432604a29f35e40b4af` |

The last two are not copied by `stage`. They are checked by `install` and `rollback`.

## Read-only baseline commands

Run only after a separate operator admission. They do not write. Save stdout on Windows under `C:\Users\user\Documents\UGV-Day36-secure-20261207\`. Do not leave the transcript on the Pi.

```bash
sha256sum \
  /var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/pixhawk_telemetry.py \
  /var/lib/ugv-day30-4e59f5a/payload/owner/owner/stop_latch_test/hold_runner.py \
  /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/owner_bridge.py \
  /var/lib/ugv-day30-4e59f5a/payload/disarm_control/ipc.py \
  /opt/ugv-disarm/package/auth/web_hmi/telemetry_bridge.py \
  /opt/ugv-disarm/package/auth/web_hmi/static/brakes.js \
  /opt/ugv-disarm/package/auth/web_hmi/templates/index.html \
  /opt/ugv-disarm/package/auth/web_hmi/app.py \
  /opt/ugv-disarm/package/disarm_control/gateway.py \
  /opt/ugv-disarm/package/disarm_control/ipc.py \
  /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/brake_link.py \
  /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/bench_brake_link.py \
  /usr/local/libexec/ugv/start_hold_only.py \
  /etc/systemd/system/ugv-hmi.service.d/zzzz-day30-4e59f5a.conf
test ! -e /var/lib/ugv-day30-4e59f5a/payload/owner/owner/web_hmi/fc_boot_guard.py
test ! -e /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/control_authority.py
test ! -e /var/lib/ugv-day30-4e59f5a/payload/owner/production_stop/web_manual_link.py
```

Compare every digest with the table above. Any difference or any of the three `test` commands failing means stop. Do not run `stage`.

## Backup set before a later install

From `DAY 35/STAGE-B-FINAL-INSTALLATION-RUNBOOK.md` section 3. This writes on the Pi, so it belongs to the install admission, not to this offline task. Copy the directory off the Pi and do not leave it there.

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

Also keep a read-only digest of the two recovery paths above in `$BK/meta` before any stop. `rollback` restores the bundle `original/`, which exists only after a successful `stage`.

## SHA256 35/35, install, rollback

These commands are the accepted runbook. Do not run them until POWER1, a new HOLD window, and a written install admission are all done. The previous 35-minute HOLD FAIL is still open.

```bash
PIN=/var/tmp/ugv-stage-b-final-source-9f84da1
BUNDLE=/var/tmp/ugv-stage-b-bundle
rm -rf "$BUNDLE"
sudo python3 "$PIN/DAY 31/integration/bundle.py" stage "$BUNDLE"
( cd "$BUNDLE" && sha256sum -c --strict "$PIN/DAY 33/STAGE-B-SHA256SUMS" )
```

`sha256sum -c --strict` must report 35 OK. Any other result: stop, do not install.

```bash
sudo python3 "$PIN/DAY 31/integration/bundle.py" install "$BUNDLE"
```

`install` itself requires root, `/run/ugv-disarm-policy/inhibit`, and `ugv-hmi.service`, `ugv-command-gateway.service`, `ugv-hmi-auth.service` all inactive. After install the live IPC digest must be `c119bccd32d0326679482a519476613cb51f004ea9cc588b6b24333dd7bdd7bf`.

Rollback, after the same stop and inhibit:

```bash
sudo python3 "$PIN/DAY 31/integration/bundle.py" rollback "$BUNDLE"
```

After a full IPC rollback the live digest is `f012923ac0b892f19f331bc3dc2fb01744c0bd5eec6e9f662420cf7de1f360b9`. If `rollback` cannot run, restore the dated `$BK` copies.

## Current deployment note

The live Owner still has the stale `backend.sock` defect recorded on 2026-12-04: after `ugv-hmi.service` stops, the socket can remain with no listener. The accepted `ipc.py` reclaims that path on the next Owner start. That file is not installed. Until the baseline check passes and install is separately admitted, do not treat the defect as closed.
